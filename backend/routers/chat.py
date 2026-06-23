"""
Chat router for TCI Shield FastAPI backend.
Handles all text chat operations with the underwriting agent.
"""

import json
import logging
import os
import re
import tempfile

from fastapi import APIRouter, File, HTTPException, UploadFile, Form
from pydantic import BaseModel
from strands import Agent

from backend.core.enums import SessionStatus
from backend.core.session_manager import (
    active_sessions,
    create_session,
    delete_session,
    get_session,
    update_last_active,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# ============================================================
# SECTION 1 -- PYDANTIC MODELS
# ============================================================

class StartChatResponse(BaseModel):
    """Returns session_id and Alex's opening message after session starts."""
    session_id: str
    message:    str


class MessageRequest(BaseModel):
    """User message sent to the agent."""
    session_id: str
    message:    str


class MessageResponse(BaseModel):
    """Agent response with optional policy data."""
    message:              str
    policy_options_ready: bool           = False
    policy_options:       dict | None    = None
    policy_issued:        bool           = False
    policy_details:       dict | None    = None
    error:                str | None     = None


class ResetRequest(BaseModel):
    """Request to reset/end a conversation."""
    session_id: str


class ResetResponse(BaseModel):
    """Confirmation of session reset."""
    session_id:     str
    message:        str           = "Session has been reset successfully"
    session_status: SessionStatus


class UploadResponse(BaseModel):
    """Result of financial document extraction."""
    message:           str
    success:           bool
    financial_details: dict | None = None


# ============================================================
# SECTION 2 -- HELPER FUNCTIONS
# ============================================================

def _clean_response(text: str) -> str:
    """Strips thinking tags from Nova Lite responses."""
    return re.sub(r"<thinking>.*?</thinking>", "", str(text), flags=re.DOTALL).strip()


def _extract_text(response) -> str:
    """Extracts clean text from Strands AgentResult."""
    try:
        msg = response.message
        if not isinstance(msg, dict):
            return _clean_response(str(response))
        content = msg.get("content", [])
        if not isinstance(content, list):
            return _clean_response(str(response))
        for block in content:
            if isinstance(block, dict) and "text" in block:
                return _clean_response(block.get("text", ""))
        return _clean_response(str(response))
    except (AttributeError, KeyError, TypeError):
        return _clean_response(str(response))


def _build_agent() -> tuple[Agent, dict]:
    """
    Creates a fresh Strands Agent and tci_session for a new conversation.
    Imports are done inline to avoid circular imports.
    """
    from backend.core.tci_agent import (
        SYSTEM_PROMPT,
        collect_business_info,
        collect_buyer_info,
        collect_financial_data,
        generate_policy_options,
        get_progress,
        issue_policy,
        nova_lite,
        run_underwriting,
        session as tci_session_template,
        set_buyer_count,
        upload_financial_document,
    )
    from backend.core.tci_agent import reset_session

    reset_session()

    # Import session after reset to get clean state
    from backend.core.tci_agent import session as tci_session

    agent = Agent(
        model=nova_lite,
        system_prompt=SYSTEM_PROMPT,
        callback_handler=None,
        tools=[
            get_progress,
            set_buyer_count,
            collect_business_info,
            collect_buyer_info,
            upload_financial_document,
            collect_financial_data,
            run_underwriting,
            generate_policy_options,
            issue_policy,
        ],
    )

    return agent, tci_session


def _check_policy_state(tci_session: dict) -> tuple[bool, dict | None, bool, dict | None]:
    """
    Checks current policy state from tci_session.

    Returns:
        (policy_options_ready, policy_options, policy_issued, policy_details)
    """
    policy_options_ready = False
    policy_options       = None
    policy_issued        = False
    policy_details       = None

    underwriting_result = tci_session.get("underwriting_result")
    selected_policy     = tci_session.get("selected_policy")

    if selected_policy:
        policy_issued  = True
        policy_details = {
            "policy_id":   selected_policy,
            "customer_id": tci_session.get("customer_id"),
            "risk_tier":   underwriting_result.get("risk_tier") if underwriting_result else None,
            "risk_score":  underwriting_result.get("final_score") if underwriting_result else None,
        }

    elif underwriting_result and underwriting_result.get("risk_tier") != "Declined":
        # Underwriting done but policy not yet issued — options should be ready
        policy_options_ready = True
        # Try to get options from session if already generated
        policy_options = tci_session.get("policy_options")

    return policy_options_ready, policy_options, policy_issued, policy_details


# ============================================================
# SECTION 3 -- ENDPOINTS
# ============================================================

@router.post("/start", response_model=StartChatResponse)
async def start_chat():
    """
    Starts a new chat session.
    Creates a fresh Agent, generates opening message from Alex.
    Returns session_id and Alex's greeting.
    """
    try:
        agent, tci_session = _build_agent()

        # Get Alex's opening message
        response = agent("Hello, I would like to apply for trade credit insurance.")
        opening_message = _extract_text(response)

        # Create session in memory
        session_id = create_session(agent, tci_session)

        logger.info(f"Chat session started: {session_id}")

        return StartChatResponse(
            session_id=session_id,
            message=opening_message,
        )

    except Exception as e:
        logger.error(f"Failed to start chat session: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to start session: {str(e)}")


@router.post("/message", response_model=MessageResponse)
async def send_message(request: MessageRequest):
    """
    Sends a user message to the agent and returns Alex's response.
    Checks for policy options and policy issuance after each response.
    """
    # Retrieve session
    session = get_session(request.session_id)
    if not session:
        raise HTTPException(
            status_code=404,
            detail="Session not found or expired. Please start a new conversation."
        )

    try:
        # Update last active timestamp
        update_last_active(request.session_id)

        agent       = session["agent"]
        tci_session = session["tci_session"]

        # Send message to agent
        response      = agent(request.message)
        response_text = _extract_text(response)

        # Check policy state after response
        policy_options_ready, policy_options, policy_issued, policy_details = _check_policy_state(tci_session)

        return MessageResponse(
            message=response_text,
            policy_options_ready=policy_options_ready,
            policy_options=policy_options,
            policy_issued=policy_issued,
            policy_details=policy_details,
        )

    except Exception as e:
        logger.error(f"Message processing failed for session {request.session_id}: {e}")
        return MessageResponse(
            message="I apologise, something went wrong. Please try again.",
            error=str(e),
        )


@router.post("/upload", response_model=UploadResponse)
async def upload_financial_document(
    session_id: str      = Form(...),
    file:       UploadFile = File(...),
):
    """
    Uploads a financial statement document.
    Extracts financial figures using Nova Multimodal.
    Stores extracted figures in the session for use in underwriting.
    """
    session = get_session(session_id)
    if not session:
        raise HTTPException(
            status_code=404,
            detail="Session not found or expired. Please start a new conversation."
        )

    try:
        update_last_active(session_id)

        # Save uploaded file to temp location
        suffix = os.path.splitext(file.filename)[1] if file.filename else ".pdf"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name

        # Extract financials using Nova Multimodal
        from backend.core.document_extractor import process_uploaded_document
        success, message, financials = process_uploaded_document(tmp_path)

        # Clean up temp file
        os.unlink(tmp_path)

        if success:
            # Store in session
            session["tci_session"]["financials"] = financials
            session["tci_session"]["progress"]["financials_collected"] = True
            update_last_active(session_id)
            logger.info(f"Financial document extracted for session: {session_id}")

        return UploadResponse(
            message=message,
            success=success,
            financial_details=financials if success else None,
        )

    except Exception as e:
        logger.error(f"Document upload failed for session {session_id}: {e}")
        return UploadResponse(
            message=f"Document processing failed: {str(e)}",
            success=False,
        )


@router.post("/reset", response_model=ResetResponse)
async def reset_chat(request: ResetRequest):
    """
    Resets a chat session.
    Saves session data to DynamoDB then deletes from memory.
    """
    session = active_sessions.get(request.session_id)

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Session not found."
        )

    try:
        # Save to DynamoDB before deleting
        _save_session_to_db(request.session_id, session)

        # Delete from memory
        delete_session(request.session_id)

        logger.info(f"Session reset: {request.session_id}")

        return ResetResponse(
            session_id=request.session_id,
            session_status=SessionStatus.reset,
        )

    except Exception as e:
        logger.error(f"Session reset failed for {request.session_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to reset session: {str(e)}")


# ============================================================
# SECTION 4 -- DB HELPER
# ============================================================

def _save_session_to_db(session_id: str, session: dict):
    """
    Saves completed session data to DynamoDB tci_sessions table.
    Called on explicit reset and by cleanup job for abandoned sessions.
    """
    try:
        import boto3
        from datetime import datetime

        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        table    = dynamodb.Table("tci_sessions")

        tci_session = session.get("tci_session", {})

        # Only store serialisable fields
        safe_session = {
            k: v for k, v in tci_session.items()
            if isinstance(v, (str, int, float, bool, list, dict, type(None)))
        }

        table.put_item(Item={
            "session_id":  session_id,
            "status":      SessionStatus.closed,
            "created_at":  session["created_at"].isoformat(),
            "last_active": session["last_active"].isoformat(),
            "closed_at":   datetime.now().isoformat(),
            "tci_session": safe_session,
        })

        logger.info(f"Session saved to DynamoDB: {session_id}")

    except Exception as e:
        logger.error(f"Failed to save session to DynamoDB {session_id}: {e}")