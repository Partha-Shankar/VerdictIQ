"""
Auth dependency — gets the current authenticated user from the Bearer token.
"""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import ACCESS_TOKEN_TYPE, extract_bearer_token, get_token_subject
from app.db.session import get_db
from app.models.user import User
from app.services.user_service import UserService


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    FastAPI dependency that extracts and validates the Bearer token,
    then returns the authenticated User.

    Raises HTTP 401 if the token is missing, invalid, or the user doesn't exist.
    """
    token = extract_bearer_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = get_token_subject(token, expected_type=ACCESS_TOKEN_TYPE)

    user_service = UserService(db)
    user = await user_service.get_by_id(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return user


# Convenience alias — same dependency, clearer name
CurrentUser = Depends(get_current_user)
