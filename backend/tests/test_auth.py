"""
Backend authentication tests.

Next.js signs a short-lived JWT carrying the Google account ID and a
role. The backend must accept only tokens it can prove came from our
frontend, and keep admin endpoints for admins.
"""

import importlib
import time

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from backend.core.config import load_settings
from backend.core.security import TOKEN_AUDIENCE, TOKEN_ISSUER, current_user, require_admin

SECRET = "s" * 32
ENV = {"DATABASE_URL": "postgresql+psycopg://u:p@h/d", "GEMINI_API_KEY": "k", "INTERNAL_AUTH_SECRET": SECRET}


def _token(secret=SECRET, algorithm="HS256", **overrides):
    now = int(time.time())
    claims = {"sub": "108234561234567890123", "role": "user", "iss": TOKEN_ISSUER,
              "aud": TOKEN_AUDIENCE, "iat": now, "exp": now + 300}
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, secret, algorithm=algorithm)


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def client():
    app = FastAPI()
    app.state.settings = load_settings(ENV)

    @app.get("/me")
    def me(user=Depends(current_user)):
        return {"user_id": user.user_id, "role": user.role}

    @app.get("/admin-only")
    def admin_only(user=Depends(require_admin)):
        return {"ok": True}

    return TestClient(app)


# ------------------------------------------------------------
# Valid tokens
# ------------------------------------------------------------

def test_valid_token_identifies_the_user(client):
    response = client.get("/me", headers=_bearer(_token()))

    assert response.json() == {"user_id": "108234561234567890123", "role": "user"}


def test_admin_reaches_admin_endpoint(client):
    response = client.get("/admin-only", headers=_bearer(_token(role="admin")))

    assert response.status_code == 200


def test_user_is_forbidden_from_admin_endpoint(client):
    response = client.get("/admin-only", headers=_bearer(_token(role="user")))

    assert response.status_code == 403


# ------------------------------------------------------------
# Rejected tokens -- all answer 401
# ------------------------------------------------------------

def test_missing_token_is_rejected(client):
    assert client.get("/me").status_code == 401


def test_non_bearer_header_is_rejected(client):
    assert client.get("/me", headers={"Authorization": f"Basic {_token()}"}).status_code == 401


@pytest.mark.parametrize(
    "bad_token",
    [
        pytest.param(_token(secret="x" * 32), id="wrong-signature"),
        pytest.param(_token(exp=int(time.time()) - 10), id="expired"),
        pytest.param(_token(aud="someone-else"), id="wrong-audience"),
        pytest.param(_token(iss="someone-else"), id="wrong-issuer"),
        pytest.param(_token(sub=None), id="no-subject"),
        pytest.param(_token(exp=None), id="no-expiry"),
        pytest.param(_token(role="superuser"), id="unknown-role"),
        pytest.param(_token(role=None), id="no-role"),
        pytest.param(_token(algorithm="none", secret=None), id="unsigned-alg-none"),
        pytest.param("not-a-jwt", id="garbage"),
    ],
)
def test_untrusted_token_is_rejected(client, bad_token):
    assert client.get("/me", headers=_bearer(bad_token)).status_code == 401


# ------------------------------------------------------------
# The real app: routes are wired to the right checks
# ------------------------------------------------------------

@pytest.fixture
def app_client(monkeypatch):
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    import backend.main
    return TestClient(importlib.reload(backend.main).app)


@pytest.mark.parametrize("path", ["/dashboard/metrics", "/hitl/queue"])
def test_admin_routes_require_a_token(app_client, path):
    assert app_client.get(path).status_code == 401


@pytest.mark.parametrize("path", ["/dashboard/metrics", "/hitl/queue"])
def test_admin_routes_refuse_normal_users(app_client, path):
    assert app_client.get(path, headers=_bearer(_token(role="user"))).status_code == 403


@pytest.mark.parametrize("path", ["/policy/latest", "/claims/CUST-0001/POL-2026-0001"])
def test_user_routes_require_a_token(app_client, path):
    assert app_client.get(path).status_code == 401


def test_health_check_stays_public(app_client):
    assert app_client.get("/health").status_code == 200
