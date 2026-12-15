# ============================================================
# TRADE CREDIT INSURANCE — CONFIGURATION
# ============================================================
# Secrets come only from environment variables (or a local .env).
# This file holds names and defaults, never secret values.
# See .env.example for the full list of variables.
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
    """
    Build Settings from environment variables.

    Reports every missing variable in one error, so a fresh deploy
    can be fixed in one pass instead of one restart per variable.
    """
    values = {name: env.get(name, "").strip() for name in REQUIRED_ENV_VARS}

    missing = [name for name, value in values.items() if not value]
    if missing:
        raise MissingSettingsError(
            f"Missing required environment variables: {', '.join(missing)}. "
            "See .env.example."
        )

    if len(values["INTERNAL_AUTH_SECRET"]) < MIN_AUTH_SECRET_LENGTH:
        raise MissingSettingsError(
            f"INTERNAL_AUTH_SECRET must be at least {MIN_AUTH_SECRET_LENGTH} characters."
        )

    cors_raw = env.get("CORS_ORIGINS", DEFAULT_CORS_ORIGINS)

    return Settings(
        database_url=values["DATABASE_URL"],
        gemini_api_key=values["GEMINI_API_KEY"],
        gemini_model=env.get("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL,
        internal_auth_secret=values["INTERNAL_AUTH_SECRET"],
        cors_origins=tuple(o.strip() for o in cors_raw.split(",") if o.strip()),
    )
