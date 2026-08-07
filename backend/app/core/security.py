"""
Security utilities:
- Password hashing (bcrypt)
- JWT access token creation & verification
- Refresh token creation & verification
- Cookie helpers
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
from fastapi import HTTPException, Request, Response, status
from jose import JWTError, jwt

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# ── Password hashing ─────────────────────────────────────────── #

def hash_password(plain_password: str) -> str:
    """Hash a plain-text password with bcrypt."""
    pw_bytes = plain_password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a bcrypt hash."""
    try:
        pw_bytes = plain_password.encode("utf-8")
        hash_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pw_bytes, hash_bytes)
    except Exception:
        return False


# ── Token types ──────────────────────────────────────────────── #
ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"


def _create_token(
    subject: str,
    token_type: str,
    expires_delta: timedelta,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """
    Create a signed JWT token.

    Args:
        subject:      User ID (UUID string) — stored in `sub` claim.
        token_type:   'access' or 'refresh' — stored in `type` claim.
        expires_delta: Token lifetime.
        extra_claims: Optional additional claims to include.
    """
    now = datetime.now(tz=UTC)
    expire = now + expires_delta

    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "iat": now,
        "exp": expire,
    }
    if extra_claims:
        payload.update(extra_claims)

    return str(jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm))


def create_access_token(user_id: str) -> str:
    """Create a short-lived JWT access token (15 min default)."""
    return _create_token(
        subject=user_id,
        token_type=ACCESS_TOKEN_TYPE,
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(user_id: str) -> str:
    """Create a long-lived JWT refresh token (7 days default)."""
    return _create_token(
        subject=user_id,
        token_type=REFRESH_TOKEN_TYPE,
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )


def decode_token(token: str) -> dict[str, Any]:
    """
    Decode and validate a JWT token.

    Returns the full payload dict.
    Raises HTTPException 401 if invalid or expired.
    """
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        return payload
    except JWTError as exc:
        logger.warning("JWT decode failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_token_subject(token: str, expected_type: str) -> str:
    """
    Decode a token and return the subject (user ID).

    Validates that the token type matches `expected_type`.
    Raises HTTPException 401 on any failure.
    """
    payload = decode_token(token)

    token_type = payload.get("type")
    if token_type != expected_type:
        logger.warning(
            "Token type mismatch",
            expected=expected_type,
            got=token_type,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    subject: str | None = payload.get("sub")
    if not subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject claim",
        )

    return subject


# ── Cookie helpers ────────────────────────────────────────────── #

REFRESH_COOKIE_NAME = settings.cookie_name


def set_refresh_cookie(response: Response, token: str, remember_me: bool = False) -> None:
    """
    Set the HTTP-only refresh token cookie on a FastAPI Response.

    Args:
        response:    FastAPI Response object.
        token:       Refresh token string.
        remember_me: If True, sets max_age for persistent storage (7 days).
                     If False, session cookie (expires when browser closes).
    """
    max_age = settings.refresh_token_expire_seconds if remember_me else None
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        domain=settings.cookie_domain,
        path=settings.cookie_path,
        max_age=max_age,
    )


def clear_refresh_cookie(response: Response) -> None:
    """Clear the refresh token cookie (logout)."""
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        domain=settings.cookie_domain,
        path=settings.cookie_path,
    )


def extract_refresh_token_from_cookie(request: Request) -> str:
    """
    Extract the refresh token from the HTTP-only cookie.
    Raises HTTPException 401 if not present.
    """
    token: str | None = request.cookies.get(REFRESH_COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token not found",
        )
    return token


# ── Bearer token extraction ───────────────────────────────────── #

def extract_bearer_token(request: Request) -> str | None:
    """
    Extract the Bearer token from the Authorization header.
    Returns None if not present (does not raise).
    """
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:]
    return None
