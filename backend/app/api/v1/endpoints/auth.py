"""
Auth endpoints — exactly matching the frontend contract:
POST /api/auth/login
POST /api/auth/register
POST /api/auth/logout
POST /api/auth/refresh
GET  /api/auth/me
POST /api/auth/change-password
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.core.logging import get_logger
from app.core.security import (
    REFRESH_TOKEN_TYPE,
    clear_refresh_cookie,
    create_access_token,
    create_refresh_token,
    extract_refresh_token_from_cookie,
    get_token_subject,
    hash_password,
    set_refresh_cookie,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User
from app.services.demo_account import is_demo_user
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    RefreshResponse,
    RegisterRequest,
    UserSchema,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/auth", tags=["auth"])
logger = get_logger(__name__)


def _build_user_schema(user: User) -> UserSchema:
    """Convert ORM User to the schema the frontend expects."""
    return UserSchema(
        id=user.id,
        email=user.email,
        firstName=user.first_name,
        lastName=user.last_name,
        fullName=user.full_name,
        practiceArea=user.practice_area,
        organization=user.organization,
        plan=user.plan,
        avatarUrl=user.avatar_url,
        createdAt=user.created_at.isoformat(),
        emailVerified=user.email_verified,
        isDemo=is_demo_user(user),
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new account",
)
async def register(
    body: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    user_service = UserService(db)

    # Check duplicate email
    existing = await user_service.get_by_email(body.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    try:
        user = await user_service.create(
            email=body.email,
            password=body.password,
            first_name=body.firstName,
            last_name=body.lastName,
            organization=body.organization,
            practice_area=body.practiceArea,
        )
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from exc

    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)
    set_refresh_cookie(response, refresh_token, remember_me=False)

    logger.info("User registered", user_id=user.id)
    return AuthResponse(
        accessToken=access_token,
        user=_build_user_schema(user),
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Login with email and password",
)
async def login(
    body: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    user_service = UserService(db)
    user = await user_service.authenticate(body.email, body.password)

    if not user:
        # Deliberate vague message — don't reveal which field is wrong
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)
    set_refresh_cookie(response, refresh_token, remember_me=body.rememberMe)

    logger.info("User logged in", user_id=user.id)
    return AuthResponse(
        accessToken=access_token,
        user=_build_user_schema(user),
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Logout — clears the refresh token cookie",
)
async def logout(
    response: Response,
    current_user: User = Depends(get_current_user),
) -> None:
    clear_refresh_cookie(response)
    logger.info("User logged out", user_id=current_user.id)


@router.post(
    "/refresh",
    response_model=RefreshResponse,
    summary="Refresh the access token using the HTTP-only cookie",
)
async def refresh_token(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> RefreshResponse:
    """
    Called automatically by the Axios interceptor on every 401.
    Reads the refresh token from the HTTP-only cookie.
    Issues a new access token AND rotates the refresh token cookie.
    """
    refresh_tok = extract_refresh_token_from_cookie(request)
    user_id = get_token_subject(refresh_tok, expected_type=REFRESH_TOKEN_TYPE)

    user_service = UserService(db)
    user = await user_service.get_by_id(user_id)
    if not user:
        clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    # Rotate refresh token to prevent reuse
    new_access = create_access_token(user.id)
    new_refresh = create_refresh_token(user.id)
    set_refresh_cookie(response, new_refresh, remember_me=True)

    logger.debug("Token refreshed", user_id=user.id)
    return RefreshResponse(accessToken=new_access)


@router.get(
    "/me",
    response_model=UserSchema,
    summary="Get the current authenticated user",
)
async def get_me(
    current_user: User = Depends(get_current_user),
) -> UserSchema:
    return _build_user_schema(current_user)


@router.post(
    "/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Change the signed-in user's password",
)
async def change_password(
    body: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Verify the current password, then store a new bcrypt hash.
    The new password must follow the registration rules (see ChangePasswordRequest).
    Refresh tokens are stateless JWTs, so other signed-in browsers stay signed in
    until their refresh token expires.
    """
    if is_demo_user(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The shared demo account's password can't be changed.",
        )
    # 400, not 401: a 401 would make the frontend try a token refresh and retry.
    if not verify_password(body.currentPassword, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    if body.newPassword == body.currentPassword:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password",
        )

    current_user.password_hash = hash_password(body.newPassword)
    await db.commit()

    logger.info("Password changed", user_id=current_user.id)
