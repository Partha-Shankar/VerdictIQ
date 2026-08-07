"""
Unit tests for app.core.security module.
"""

from __future__ import annotations

import pytest
from app.core.security import (
    ACCESS_TOKEN_TYPE,
    REFRESH_COOKIE_NAME,
    REFRESH_TOKEN_TYPE,
    clear_refresh_cookie,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_token_subject,
    hash_password,
    set_refresh_cookie,
    verify_password,
)
from fastapi import HTTPException, Response


def test_password_hashing() -> None:
    password = "SecurePassword123!"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_access_token_creation_and_decoding() -> None:
    user_id = "test-uuid-1234"
    token = create_access_token(user_id)

    payload = decode_token(token)
    assert payload["sub"] == user_id
    assert payload["type"] == ACCESS_TOKEN_TYPE
    assert get_token_subject(token, expected_type=ACCESS_TOKEN_TYPE) == user_id


def test_refresh_token_creation_and_decoding() -> None:
    user_id = "test-uuid-5678"
    token = create_refresh_token(user_id)

    payload = decode_token(token)
    assert payload["sub"] == user_id
    assert payload["type"] == REFRESH_TOKEN_TYPE
    assert get_token_subject(token, expected_type=REFRESH_TOKEN_TYPE) == user_id


def test_token_type_mismatch_raises_401() -> None:
    user_id = "test-uuid-9999"
    token = create_access_token(user_id)

    with pytest.raises(HTTPException) as exc_info:
        get_token_subject(token, expected_type=REFRESH_TOKEN_TYPE)

    assert exc_info.value.status_code == 401
    assert "Invalid token type" in exc_info.value.detail


def test_cookie_helpers() -> None:
    response = Response()
    set_refresh_cookie(response, "test-token-value", remember_me=True)

    # Check set-cookie header in response
    cookies_header = response.headers.get("set-cookie", "")
    assert REFRESH_COOKIE_NAME in cookies_header
    assert "test-token-value" in cookies_header
    assert "httponly" in cookies_header.lower()

    clear_response = Response()
    clear_refresh_cookie(clear_response)
    clear_header = clear_response.headers.get("set-cookie", "")
    assert REFRESH_COOKIE_NAME in clear_header
