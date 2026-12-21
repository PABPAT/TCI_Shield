# ============================================================
# TRADE CREDIT INSURANCE — CONFIGURATION
# ============================================================
# Store all API keys and configuration here.
# NEVER commit this file to GitHub or share it publicly.
# Add config.py to your .gitignore file.
# ============================================================
import os
from dataclasses import dataclass
from typing import Mapping

from dotenv import load_dotenv

load_dotenv()
COMPANIES_HOUSE_API_KEY = os.getenv("COMPANIES_HOUSE_API_KEY")
APP_PASSWORD = os.getenv("APP_PASSWORD")
COMPANIES_HOUSE_BASE_URL = "https://api.company-information.service.gov.uk"

# AWS Configuration
AWS_REGION = "us-east-1"

# Nova Model IDs
NOVA_LITE_MODEL_ID   = "us.amazon.nova-2-lite-v1:0"
NOVA_SONIC_MODEL_ID  = "amazon.nova-2-sonic-v1:0"

# DynamoDB Table Names
TABLE_CUSTOMERS = "tci_customers"
TABLE_BUYERS    = "tci_buyers"


# ============================================================
# STARTUP SETTINGS
# ============================================================

REQUIRED_ENV_VARS = ("DATABASE_URL", "GEMINI_API_KEY", "INTERNAL_AUTH_SECRET")
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_CORS_ORIGINS = "http://localhost:3000"

# HS256 needs a key at least as long as its 256-bit output.
MIN_AUTH_SECRET_LENGTH = 32


class MissingSettingsError(RuntimeError):
    """Raised at startup when required configuration is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    database_url: str
    gemini_api_key: str
    gemini_model: str
    internal_auth_secret: str
    cors_origins: tuple[str, ...]


def load_settings(env: Mapping[str, str] = os.environ) -> Settings:
    """Build Settings from environment variables, failing fast on bad config."""
    required = _read_required(env)
    _check_auth_secret_length(required["INTERNAL_AUTH_SECRET"])

    return Settings(
        database_url=required["DATABASE_URL"],
        gemini_api_key=required["GEMINI_API_KEY"],
        gemini_model=env.get("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL,
        internal_auth_secret=required["INTERNAL_AUTH_SECRET"],
        cors_origins=_parse_origins(env.get("CORS_ORIGINS", DEFAULT_CORS_ORIGINS)),
    )


def _read_required(env: Mapping[str, str]) -> dict[str, str]:
    """
    Return every required variable, or raise one error naming all missing ones,
    so a fresh deploy can be fixed in one pass instead of one restart per variable.
    """
    values = {name: env.get(name, "").strip() for name in REQUIRED_ENV_VARS}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise MissingSettingsError(
            f"Missing required environment variables: {', '.join(missing)}. "
            "See .env.example."
        )
    return values


def _check_auth_secret_length(secret: str) -> None:
    if len(secret) < MIN_AUTH_SECRET_LENGTH:
        raise MissingSettingsError(
            f"INTERNAL_AUTH_SECRET must be at least {MIN_AUTH_SECRET_LENGTH} characters."
        )


def _parse_origins(raw: str) -> tuple[str, ...]:
    """'https://a.com, https://b.com,' -> ('https://a.com', 'https://b.com')"""
    return tuple(origin.strip() for origin in raw.split(",") if origin.strip())
