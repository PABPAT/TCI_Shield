"""
Who is calling: verify the token Next.js signs for every backend request.

Token contract (Next.js signs, backend verifies):
    alg  HS256 with INTERNAL_AUTH_SECRET
    sub  Google account ID -- no email, so no personal data reaches the backend
    role "user" or "admin" (Next.js grants admin only for ADMIN_EMAILS)
    iss  "tci-shield-web", aud "tci-shield-api"
    exp  short-lived (Next.js uses 5 minutes)
"""

from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.core.enums import UserRole

TOKEN_ISSUER = "tci-shield-web"
TOKEN_AUDIENCE = "tci-shield-api"

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    role: UserRole


def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> AuthenticatedUser:
    """FastAPI dependency: the verified caller, or 401."""
    if credentials is None:
        raise _unauthorised("Missing bearer token")
    secret = request.app.state.settings.internal_auth_secret
    return _verify(credentials.credentials, secret)


def require_admin(user: AuthenticatedUser = Depends(current_user)) -> AuthenticatedUser:
    """FastAPI dependency: the verified caller if they are an admin, otherwise 403."""
    if user.role is not UserRole.admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    return user


def _verify(token: str, secret: str) -> AuthenticatedUser:
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],  # pinned: never trust the algorithm the token names
            audience=TOKEN_AUDIENCE,
            issuer=TOKEN_ISSUER,
            options={"require": ["sub", "role", "exp", "iss", "aud"]},
        )
        return AuthenticatedUser(user_id=claims["sub"], role=UserRole(claims["role"]))
    except (jwt.InvalidTokenError, ValueError) as error:
        raise _unauthorised("Invalid token") from error


def _unauthorised(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"})
