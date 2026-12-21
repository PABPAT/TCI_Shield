"""
Tests for startup settings loading.

The app must refuse to start with a clear message when a required
environment variable is missing, instead of failing later mid-request.
"""

import pytest

from backend.core.config import (
    DEFAULT_CORS_ORIGINS,
    DEFAULT_GEMINI_MODEL,
    MissingSettingsError,
    load_settings,
)

VALID_ENV = {
    "DATABASE_URL":         "postgresql+psycopg://user:pass@localhost/tci",
    "GEMINI_API_KEY":       "test-gemini-key",
    "INTERNAL_AUTH_SECRET": "x" * 32,
}


def test_loads_required_values():
    settings = load_settings(VALID_ENV)

    assert settings.database_url == VALID_ENV["DATABASE_URL"]
    assert settings.gemini_api_key == VALID_ENV["GEMINI_API_KEY"]
    assert settings.internal_auth_secret == VALID_ENV["INTERNAL_AUTH_SECRET"]


def test_optional_values_fall_back_to_defaults():
    settings = load_settings(VALID_ENV)

    assert settings.gemini_model == DEFAULT_GEMINI_MODEL
    assert settings.cors_origins == (DEFAULT_CORS_ORIGINS,)


def test_cors_origins_are_split_and_trimmed():
    env = {**VALID_ENV, "CORS_ORIGINS": "https://a.example, https://b.example ,"}

    assert load_settings(env).cors_origins == ("https://a.example", "https://b.example")


@pytest.mark.parametrize("missing", ["DATABASE_URL", "GEMINI_API_KEY", "INTERNAL_AUTH_SECRET"])
def test_missing_required_value_names_the_variable(missing):
    env = {k: v for k, v in VALID_ENV.items() if k != missing}

    with pytest.raises(MissingSettingsError, match=missing):
        load_settings(env)


def test_blank_value_counts_as_missing():
    env = {**VALID_ENV, "GEMINI_API_KEY": "   "}

    with pytest.raises(MissingSettingsError, match="GEMINI_API_KEY"):
        load_settings(env)


def test_all_missing_values_are_reported_together():
    with pytest.raises(MissingSettingsError) as error:
        load_settings({})

    message = str(error.value)
    assert all(name in message for name in VALID_ENV)


def test_short_auth_secret_is_rejected():
    env = {**VALID_ENV, "INTERNAL_AUTH_SECRET": "too-short"}

    with pytest.raises(MissingSettingsError, match="at least 32"):
        load_settings(env)
