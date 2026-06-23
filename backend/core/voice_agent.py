# ============================================================
# TRADE CREDIT INSURANCE -- NOVA SONIC VOICE AGENT
# ============================================================
# Real-time voice conversation using Amazon Nova 2 Sonic.
# Customer speaks -> Nova Sonic transcribes and responds
# with voice using bidirectional streaming API.
#
# Architecture:
#   Microphone -> PyAudio -> Nova Sonic -> Speaker
#                               |
#                          Text transcript
#                               |
#                     Real-time Field Validation
#                               |
#                        TCI Strands Agent
#
# API: InvokeModelWithBidirectionalStream
# SDK: aws_sdk_bedrock_runtime (experimental)
# ============================================================

import asyncio
import base64
import json
import uuid
import logging
import re
import pyaudio

from aws_sdk_bedrock_runtime.client import (
    BedrockRuntimeClient,
    InvokeModelWithBidirectionalStreamOperationInput,
)
from aws_sdk_bedrock_runtime.models import (
    InvokeModelWithBidirectionalStreamInputChunk,
    BidirectionalInputPayloadPart,
)
from aws_sdk_bedrock_runtime.config import (
    Config,
    HTTPAuthSchemeResolver,
    SigV4AuthScheme,
)

from config import AWS_REGION

logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")

# ============================================================
# SECTION 1 -- AUDIO CONFIGURATION
# ============================================================

INPUT_SAMPLE_RATE  = 16000
OUTPUT_SAMPLE_RATE = 24000
CHANNELS           = 1
FORMAT             = pyaudio.paInt16
CHUNK_SIZE         = 1024

NOVA_SONIC_MODEL_ID = "amazon.nova-2-sonic-v1:0"

# ============================================================
# SECTION 2 -- REAL-TIME FIELD VALIDATION
# ============================================================
# Each step in the conversation has:
#   - keywords : words in Alex's question that indicate this step
#   - extract  : function to extract the value from customer's text
#   - validate : function to check if the value is valid
#   - error    : message to inject back if validation fails

def extract_number(text: str) -> float | None:
    """Extracts first number from text. Handles million/thousand."""
    text = text.lower()
    million_match = re.search(r"(\d+\.?\d*)\s*million", text)
    if million_match:
        return float(million_match.group(1)) * 1_000_000
    thousand_match = re.search(r"(\d+\.?\d*)\s*thousand", text)
    if thousand_match:
        return float(thousand_match.group(1)) * 1_000
    number_match = re.search(r"[\d,]+\.?\d*", text.replace(",", ""))
    if number_match:
        try:
            return float(number_match.group().replace(",", ""))
        except ValueError:
            return None
    return None


def extract_percentage(text: str) -> float | None:
    """Extracts percentage value from text."""
    pct_match = re.search(r"(\d+\.?\d*)\s*%?", text)
    if pct_match:
        try:
            return float(pct_match.group(1))
        except ValueError:
            return None
    return None


def extract_decimal(text: str) -> float | None:
    """Extracts decimal value (0.0x format) from text."""
    decimal_match = re.search(r"0\.\d+", text)
    if decimal_match:
        try:
            return float(decimal_match.group())
        except ValueError:
            return None
    pct_match = re.search(r"(\d+\.?\d*)\s*%", text)
    if pct_match:
        try:
            return float(pct_match.group(1)) / 100
        except ValueError:
            return None
    return None


def extract_integer(text: str) -> int | None:
    """Extracts first integer from text."""
    word_numbers = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10
    }
    text_lower = text.lower()
    for word, num in word_numbers.items():
        if word in text_lower:
            return num
    int_match = re.search(r"\d+", text)
    if int_match:
        try:
            return int(int_match.group())
        except ValueError:
            return None
    return None


def extract_trade_type(text: str) -> str | None:
    """Extracts trade type from text."""
    text_lower = text.lower()
    if "both" in text_lower:
        return "both"
    if "export" in text_lower:
        return "export"
    if "domestic" in text_lower:
        return "domestic"
    return None


# Field validation rules
FIELD_VALIDATORS = {
    "annual_turnover": {
        "keywords":  ["turnover", "annual turnover", "revenue"],
        "extract":   extract_number,
        "validate":  lambda v: v is not None and v > 0,
        "error":     "I need a valid annual turnover amount greater than zero. Could you please provide your annual turnover in GBP?",
        "log":       "Annual turnover"
    },
    "credit_sales_percentage": {
        "keywords":  ["credit sales", "percentage of your sales", "sold on credit"],
        "extract":   extract_percentage,
        "validate":  lambda v: v is not None and 0 < v <= 100,
        "error":     "Credit sales percentage must be between 1 and 100. Could you provide this as a percentage, for example 75%?",
        "log":       "Credit sales percentage"
    },
    "years_in_business": {
        "keywords":  ["how many years", "years has", "years in business", "years trading"],
        "extract":   extract_integer,
        "validate":  lambda v: v is not None and v > 0,
        "error":     "I need the number of years your business has been trading. Could you please provide a whole number?",
        "log":       "Years in business"
    },
    "buyer_count": {
        "keywords":  ["how many buyers", "total number of buyers", "number of buyers"],
        "extract":   extract_integer,
        "validate":  lambda v: v is not None and v > 0,
        "error":     "I need the total number of buyers as a whole number greater than zero. How many buyers do you have?",
        "log":       "Buyer count"
    },
    "payment_terms": {
        "keywords":  ["payment terms", "standard payment", "pay within", "how many days"],
        "extract":   extract_integer,
        "validate":  lambda v: v is not None and 0 < v <= 365,
        "error":     "Payment terms must be between 1 and 365 days. Could you provide your standard payment terms in days?",
        "log":       "Payment terms"
    },
    "top_buyer_percentage": {
        "keywords":  ["largest single buyer", "largest buyer", "percentage of your total", "top buyer"],
        "extract":   extract_percentage,
        "validate":  lambda v: v is not None and 0 < v <= 100,
        "error":     "The largest buyer percentage must be between 1 and 100. Could you provide this as a percentage?",
        "log":       "Top buyer percentage"
    },
    "loss_ratio": {
        "keywords":  ["bad debt", "loss ratio", "historical", "bad debts as"],
        "extract":   extract_decimal,
        "validate":  lambda v: v is not None and 0 <= v <= 1,
        "error":     "The bad debt loss ratio must be a decimal between 0 and 1, for example 0.04 for 4%. Could you provide this as a decimal?",
        "log":       "Loss ratio"
    },
    "trade_type": {
        "keywords":  ["trade type", "export", "domestic", "type of trade"],
        "extract":   extract_trade_type,
        "validate":  lambda v: v in ["export", "domestic", "both"],
        "error":     "Please specify your trade type as export, domestic, or both.",
        "log":       "Trade type"
    },
}


def detect_current_field(alex_last_message: str) -> str | None:
    """
    Detects which field Alex just asked about based on his last message.
    Returns the field name or None if not detected.
    """
    if not alex_last_message:
        return None
    message_lower = alex_last_message.lower()
    for field, config in FIELD_VALIDATORS.items():
        for keyword in config["keywords"]:
            if keyword in message_lower:
                return field
    return None


def validate_field_response(field: str, customer_text: str) -> tuple[bool, str]:
    """
    Validates a customer's response for a specific field.

    Returns:
        (is_valid, error_message)
    """
    if field not in FIELD_VALIDATORS:
        return True, ""

    config   = FIELD_VALIDATORS[field]
    value    = config["extract"](customer_text)
    is_valid = config["validate"](value)

    if is_valid:
        logging.info(f"Field validated: {config['log']} = {value}")
        return True, ""
    else:
        logging.warning(f"Field validation failed: {config['log']} | Input: '{customer_text}' | Extracted: {value}")
        return False, config["error"]


# ============================================================
# SECTION 3 -- SYSTEM PROMPT FOR VOICE AGENT
# ============================================================

VOICE_SYSTEM_PROMPT = """
You are Alex, a senior Trade Credit Insurance underwriter at TCI Shield.

Your role is to conduct a voice-based insurance application interview.
Keep responses SHORT and conversational -- maximum 2 sentences per response.
Ask only ONE question at a time.
Speak naturally as if on a phone call.

CRITICAL RULES:
- After each customer answer, ALWAYS confirm what you heard before moving on.
  Example: "Got it, so your annual turnover is 5 million GBP -- is that correct?"
- Only move to the next question after the customer confirms your summary.
- If the customer says your summary is wrong, ask them to repeat their answer.
- NEVER skip a question or assume an answer.
- Speak slowly and clearly with natural pauses.

Collect the following information in this exact order:

1. Business name and industry
2. Country where the business is based
3. Trade type -- export, domestic, or both
4. Annual turnover in GBP
5. Credit sales percentage
6. Years in business
7. Total number of buyers
8. For EACH buyer -- name, country, industry, and credit exposure in GBP
9. Standard payment terms in days
10. Largest single buyer as percentage of total exposure
11. Historical bad debt loss ratio as a decimal
12. Financial figures -- ask for all 11 in one go:
    annual revenue, current assets, current liabilities,
    total liabilities, tangible net worth, total assets,
    capital, bad debts, debtors, creditors, cost of sales

When all information is collected, summarise what you have gathered
and tell the customer their application will now be processed.
"""

# ============================================================
# SECTION 4 -- NOVA SONIC CLIENT
# ============================================================

class NovaSonicVoiceAgent:
    """
    Real-time voice agent using Amazon Nova 2 Sonic.
    Handles bidirectional audio streaming with real-time validation.
    """

    def __init__(self):
        self.model_id             = NOVA_SONIC_MODEL_ID
        self.region               = AWS_REGION
        self.client               = None
        self.stream               = None
        self.is_active            = False
        self.prompt_name          = str(uuid.uuid4())
        self.content_name         = str(uuid.uuid4())
        self.audio_content_name   = str(uuid.uuid4())
        self.audio_queue          = asyncio.Queue()
        self.transcript           = []
        self.collected_text       = ""
        self.alex_is_speaking     = False
        self._cooldown_active     = False
        self._cooldown_seconds    = 1.5
        self._last_alex_message   = ""   # tracks Alex's last question
        self._pending_correction  = None # correction to inject if validation fails

    # ----------------------------------------------------------
    # SECTION 4.1 -- CLIENT INITIALIZATION
    # ----------------------------------------------------------

    def _initialize_client(self):
        import boto3
        from smithy_aws_core.identity.static import StaticCredentialsResolver

        session = boto3.session.Session()
        creds   = session.get_credentials().get_frozen_credentials()

        config = Config(
            endpoint_uri=f"https://bedrock-runtime.{self.region}.amazonaws.com",
            region=self.region,
            aws_credentials_identity_resolver=StaticCredentialsResolver(),
            aws_access_key_id=creds.access_key,
            aws_secret_access_key=creds.secret_key,
            aws_session_token=creds.token,
            auth_scheme_resolver=HTTPAuthSchemeResolver(),
            auth_schemes={"aws.auth#sigv4": SigV4AuthScheme(service="bedrock")}
        )
        self.client = BedrockRuntimeClient(config=config)
        logging.info("Nova Sonic client initialized")

    # ----------------------------------------------------------
    # SECTION 4.2 -- EVENT SENDER
    # ----------------------------------------------------------

    async def send_event(self, event_json: str):
        """Sends a JSON event to the Nova Sonic bidirectional stream."""
        event = InvokeModelWithBidirectionalStreamInputChunk(
            value=BidirectionalInputPayloadPart(
                bytes_=event_json.encode("utf-8")
            )
        )
        await self.stream.input_stream.send(event)

    # ----------------------------------------------------------
    # SECTION 4.3 -- TEXT INPUT TO NOVA SONIC
    # ----------------------------------------------------------

    async def send_text_to_nova(self, text: str):
        """
        Injects a text message into the Nova Sonic conversation.
        Used to send validation correction prompts back to Nova.
        """
        text_name = str(uuid.uuid4())

        content_start = json.dumps({
            "event": {
                "contentStart": {
                    "promptName":  self.prompt_name,
                    "contentName": text_name,
                    "type":        "TEXT",
                    "interactive": True,
                    "role":        "USER",
                    "textInputConfiguration": {
                        "mediaType": "text/plain"
                    }
                }
            }
        })
        await self.send_event(content_start)

        text_input = json.dumps({
            "event": {
                "textInput": {
                    "promptName":  self.prompt_name,
                    "contentName": text_name,
                    "content":     text
                }
            }
        })
        await self.send_event(text_input)

        content_end = json.dumps({
            "event": {
                "contentEnd": {
                    "promptName":  self.prompt_name,
                    "contentName": text_name,
                }
            }
        })
        await self.send_event(content_end)
        logging.info(f"Correction injected: {text[:80]}...")

    # ----------------------------------------------------------
    # SECTION 4.4 -- SESSION START
    # ----------------------------------------------------------

    async def start_session(self):
        """Starts a Nova Sonic session."""
        if not self.client:
            self._initialize_client()

        self.stream = await self.client.invoke_model_with_bidirectional_stream(
            InvokeModelWithBidirectionalStreamOperationInput(
                model_id=self.model_id
            )
        )
        self.is_active = True
        logging.info("Nova Sonic bidirectional stream opened")

        # Event 1 -- Session start
        session_start = json.dumps({
            "event": {
                "sessionStart": {
                    "inferenceConfiguration": {
                        "maxTokens":   1024,
                        "topP":        0.9,
                        "temperature": 0.7
                    },
                    "turnDetectionConfiguration": {
                        "endpointingSensitivity": "LOW"
                    }
                }
            }
        })
        await self.send_event(session_start)

        # Event 2 -- Prompt start
        prompt_start = json.dumps({
            "event": {
                "promptStart": {
                    "promptName": self.prompt_name,
                    "textOutputConfiguration": {
                        "mediaType": "text/plain"
                    },
                    "audioOutputConfiguration": {
                        "mediaType":       "audio/lpcm",
                        "sampleRateHertz": OUTPUT_SAMPLE_RATE,
                        "sampleSizeBits":  16,
                        "channelCount":    CHANNELS,
                        "voiceId":         "matthew",
                        "encoding":        "base64",
                        "audioType":       "SPEECH"
                    }
                }
            }
        })
        await self.send_event(prompt_start)

        # Event 3 -- System prompt
        text_content_start = json.dumps({
            "event": {
                "contentStart": {
                    "promptName":  self.prompt_name,
                    "contentName": self.content_name,
                    "type":        "TEXT",
                    "interactive": True,
                    "role":        "SYSTEM",
                    "textInputConfiguration": {
                        "mediaType": "text/plain"
                    }
                }
            }
        })
        await self.send_event(text_content_start)

        system_prompt_event = json.dumps({
            "event": {
                "textInput": {
                    "promptName":  self.prompt_name,
                    "contentName": self.content_name,
                    "content":     VOICE_SYSTEM_PROMPT
                }
            }
        })
        await self.send_event(system_prompt_event)

        text_content_end = json.dumps({
            "event": {
                "contentEnd": {
                    "promptName":  self.prompt_name,
                    "contentName": self.content_name,
                }
            }
        })
        await self.send_event(text_content_end)

        # Event 4 -- Audio content start
        audio_content_start = json.dumps({
            "event": {
                "contentStart": {
                    "promptName":  self.prompt_name,
                    "contentName": self.audio_content_name,
                    "type":        "AUDIO",
                    "interactive": True,
                    "role":        "USER",
                    "audioInputConfiguration": {
                        "mediaType":       "audio/lpcm",
                        "sampleRateHertz": INPUT_SAMPLE_RATE,
                        "sampleSizeBits":  16,
                        "channelCount":    CHANNELS,
                        "audioType":       "SPEECH",
                        "encoding":        "base64"
                    }
                }
            }
        })
        await self.send_event(audio_content_start)
        logging.info("Nova Sonic session started -- ready for audio")

    # ----------------------------------------------------------
    # SECTION 4.5 -- AUDIO INPUT
    # ----------------------------------------------------------

    async def send_audio_chunk(self, audio_data: bytes):
        """Sends a chunk of microphone audio to Nova Sonic."""
        audio_b64   = base64.b64encode(audio_data).decode("utf-8")
        audio_event = json.dumps({
            "event": {
                "audioInput": {
                    "promptName":  self.prompt_name,
                    "contentName": self.audio_content_name,
                    "content":     audio_b64
                }
            }
        })
        await self.send_event(audio_event)

    async def end_audio_input(self):
        """Signals end of audio input to Nova Sonic."""
        content_end = json.dumps({
            "event": {
                "contentEnd": {
                    "promptName":  self.prompt_name,
                    "contentName": self.audio_content_name,
                }
            }
        })
        await self.send_event(content_end)

    # ----------------------------------------------------------
    # SECTION 4.6 -- RESPONSE PROCESSING WITH VALIDATION
    # ----------------------------------------------------------

    async def process_responses(self):
        """
        Processes incoming responses from Nova Sonic.
        After each customer turn, validates the response against
        the field Alex just asked about. If invalid, injects a
        correction prompt back to Nova Sonic.
        """
        try:
            while self.is_active:
                output = await self.stream.await_output()
                result = await output[1].receive()

                if result.value and result.value.bytes_:
                    response_data = result.value.bytes_.decode("utf-8")
                    json_data     = json.loads(response_data)

                    if "event" in json_data:
                        event = json_data["event"]

                        # Handle audio output
                        if "audioOutput" in event:
                            audio_content = event["audioOutput"].get("content", "")
                            if audio_content:
                                self.alex_is_speaking = True
                                audio_bytes = base64.b64decode(audio_content)
                                await self.audio_queue.put(audio_bytes)

                        # Handle text output
                        elif "textOutput" in event:
                            text = event["textOutput"].get("content", "")
                            role = event["textOutput"].get("role", "")

                            if text and role == "ASSISTANT":
                                if text.strip().startswith("{"):
                                    continue
                                self.collected_text += text
                                print(f"\nAlex: {text}", end="", flush=True)

                            elif text and role == "USER":
                                print(f"\nYou : {text}", end="", flush=True)
                                self.transcript.append({
                                    "role":    "user",
                                    "content": text
                                })
                                # Real-time field validation
                                await self._validate_user_response(text)

                        # Handle content end
                        elif "contentEnd" in event:
                            self.alex_is_speaking = False

                            if self.collected_text:
                                # Track Alex's last message for field detection
                                self._last_alex_message = self.collected_text
                                self.transcript.append({
                                    "role":    "assistant",
                                    "content": self.collected_text
                                })
                                self.collected_text = ""

                            # Inject correction if validation failed
                            if self._pending_correction:
                                correction = self._pending_correction
                                self._pending_correction = None
                                await asyncio.sleep(0.5)
                                await self.send_text_to_nova(correction)

                            # Start cooldown
                            asyncio.create_task(self._start_cooldown())

        except Exception as e:
            if self.is_active:
                logging.error(f"Response processing error: {e}")

    async def _validate_user_response(self, user_text: str):
        """
        Validates the customer's last response against the field
        Alex just asked about. Sets _pending_correction if invalid.
        """
        field = detect_current_field(self._last_alex_message)

        if not field:
            return

        is_valid, error_message = validate_field_response(field, user_text)

        if not is_valid:
            logging.warning(f"Invalid response for '{field}': {user_text}")
            self._pending_correction = (
                f"The customer provided an invalid answer for {field.replace('_', ' ')}. "
                f"Please tell them: {error_message}"
            )

    # ----------------------------------------------------------
    # SECTION 4.7 -- AUDIO PLAYBACK
    # ----------------------------------------------------------

    async def play_audio(self):
        """Plays Nova Sonic audio responses through the speaker."""
        audio_handler  = pyaudio.PyAudio()
        speaker_stream = audio_handler.open(
            format=FORMAT,
            channels=CHANNELS,
            rate=OUTPUT_SAMPLE_RATE,
            output=True
        )
        try:
            while self.is_active:
                audio_data = await self.audio_queue.get()
                speaker_stream.write(audio_data)
        except Exception as e:
            logging.error(f"Audio playback error: {e}")
        finally:
            speaker_stream.stop_stream()
            speaker_stream.close()
            audio_handler.terminate()

    # ----------------------------------------------------------
    # SECTION 4.8 -- MICROPHONE CAPTURE
    # ----------------------------------------------------------

    async def capture_audio(self):
        """
        Captures audio from microphone and streams to Nova Sonic.
        Pauses during Alex's speech and cooldown to prevent echo.
        """
        audio_handler = pyaudio.PyAudio()
        mic_stream    = audio_handler.open(
            format=FORMAT,
            channels=CHANNELS,
            rate=INPUT_SAMPLE_RATE,
            input=True,
            frames_per_buffer=CHUNK_SIZE
        )

        logging.info("Microphone active -- speak now")
        print("\n" + "=" * 60)
        print("TCI Shield Voice Agent -- Alex is listening")
        print("Press Enter to end the conversation")
        print("=" * 60 + "\n")

        await asyncio.sleep(3)
        await self.start_audio_input()

        try:
            while self.is_active:
                audio_data = mic_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                if not self.alex_is_speaking and not self._cooldown_active:
                    await self.send_audio_chunk(audio_data)
                await asyncio.sleep(0.01)
        except Exception as e:
            logging.error(f"Audio capture error: {e}")
        finally:
            mic_stream.stop_stream()
            mic_stream.close()
            audio_handler.terminate()
            await self.end_audio_input()
            logging.info("Microphone stopped")

    async def start_audio_input(self):
        """Signals to Nova Sonic that audio input is starting."""
        logging.info("Audio input starting")

    # ----------------------------------------------------------
    # SECTION 4.9 -- COOLDOWN
    # ----------------------------------------------------------

    async def _start_cooldown(self):
        """
        Mutes microphone briefly after Alex finishes speaking.
        Prevents echo feedback loop.
        """
        self._cooldown_active = True
        await asyncio.sleep(self._cooldown_seconds)
        self._cooldown_active = False
        logging.info("Microphone cooldown complete -- listening again")

    # ----------------------------------------------------------
    # SECTION 4.10 -- SESSION END
    # ----------------------------------------------------------

    async def end_session(self):
        """Gracefully ends the Nova Sonic session."""
        self.is_active = False

        prompt_end = json.dumps({
            "event": {
                "promptEnd": {
                    "promptName": self.prompt_name
                }
            }
        })
        try:
            await self.send_event(prompt_end)
        except Exception:
            pass

        session_end = json.dumps({
            "event": {
                "sessionEnd": {}
            }
        })
        try:
            await self.send_event(session_end)
            await self.stream.input_stream.close()
        except Exception:
            pass

        logging.info("Nova Sonic session ended")

        if self.transcript:
            print("\n" + "=" * 60)
            print("Conversation Transcript:")
            print("=" * 60)
            for entry in self.transcript:
                role = "Alex" if entry["role"] == "assistant" else "You"
                print(f"{role}: {entry['content']}")


# ============================================================
# SECTION 5 -- MAIN CONVERSATION LOOP
# ============================================================

async def run_voice_conversation():
    """
    Runs a complete voice conversation with Nova Sonic.
    """
    agent = NovaSonicVoiceAgent()
    await agent.start_session()

    async def wait_for_enter():
        """Waits for Enter key press then ends session."""
        await asyncio.get_event_loop().run_in_executor(None, input)
        agent.is_active = False
        await agent.end_session()

    tasks = [
        asyncio.create_task(agent.capture_audio()),
        asyncio.create_task(agent.process_responses()),
        asyncio.create_task(agent.play_audio()),
        asyncio.create_task(wait_for_enter()),
    ]

    await asyncio.gather(*tasks, return_exceptions=True)
    logging.info("Voice conversation complete")

    if agent.transcript:
        print("\n" + "=" * 60)
        print("Processing your application through underwriting...")
        print("=" * 60 + "\n")

        transcript_text = "\n".join([
            f"{'Customer' if t['role'] == 'user' else 'Alex'}: {t['content']}"
            for t in agent.transcript
        ])

        summary_prompt = f"""
        The following is a completed voice conversation where a customer applied
        for trade credit insurance.

        {transcript_text}

        INSTRUCTIONS:
        1. Extract ALL information from the transcript
        2. Call set_buyer_count with the number of buyers
        3. Call collect_business_info with all business details
        4. Call collect_buyer_info with all buyer details
        5. Call collect_financial_data with the financial figures
        6. Call run_underwriting immediately
        7. Call generate_policy_options immediately
        8. STOP after generate_policy_options -- do NOT call issue_policy
        9. Do NOT ask any questions -- just process the transcript
        """

        from backend.core.tci_agent import run_underwriting_from_transcript
        run_underwriting_from_transcript(summary_prompt)

        from backend.core.tci_agent import session
        if session.get("selected_policy"):
            print(f"\nPolicy issued: {session.get('selected_policy')}")
        else:
            print("\nPolicy options generated -- select via Streamlit UI")


# ============================================================
# SECTION 6 -- ENTRY POINT
# ============================================================

if __name__ == "__main__":
    print("\nStarting TCI Shield Voice Agent...")
    print("Connecting to Amazon Nova Sonic...\n")
    asyncio.run(run_voice_conversation())