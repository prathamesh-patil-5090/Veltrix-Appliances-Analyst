from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.auth.deps import CurrentUser, DbSession, Superuser
from app.auth.service import (
    authenticate_user,
    change_password,
    issue_tokens,
    logout_all_sessions,
    register_user,
    revoke_refresh_token,
    rotate_refresh_token,
    update_profile,
)
from app.config import get_settings
from app.schemas.auth import LoginJSON, TokenResponse
from app.schemas.user import PasswordChange, ProfileUpdate, UserCreate, UserPublic
from app.security import limiter

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
@limiter.limit(get_settings().rate_limit_auth)
async def login_oauth2(
    request: Request,
    response: Response,
    db: DbSession,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> TokenResponse:
    """OAuth2 password form login (Swagger Authorize compatible).

    Username field is the user's email.
    """
    user = await authenticate_user(db, form_data.username, form_data.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await issue_tokens(db=db, user=user, response=response, request=request)


@router.post("/login/json", response_model=TokenResponse)
@limiter.limit(get_settings().rate_limit_auth)
async def login_json(
    request: Request,
    response: Response,
    db: DbSession,
    body: LoginJSON,
) -> TokenResponse:
    """JSON login for SPA clients."""
    user = await authenticate_user(db, body.email, body.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await issue_tokens(db=db, user=user, response=response, request=request)


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit(get_settings().rate_limit_auth)
async def refresh(
    request: Request,
    response: Response,
    db: DbSession,
) -> TokenResponse:
    settings = get_settings()
    raw = request.cookies.get(settings.refresh_cookie_name)
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token",
        )
    return await rotate_refresh_token(
        db=db,
        raw_token=raw,
        response=response,
        request=request,
        settings=settings,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(get_settings().rate_limit_auth)
async def logout(
    request: Request,
    response: Response,
    db: DbSession,
) -> None:
    settings = get_settings()
    raw = request.cookies.get(settings.refresh_cookie_name)
    await revoke_refresh_token(
        db=db,
        raw_token=raw,
        response=response,
        settings=settings,
    )


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(get_settings().rate_limit_auth)
async def logout_all(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
) -> None:
    """Revoke every refresh session and bump token_version."""
    await logout_all_sessions(
        db=db,
        user=current_user,
        response=response,
    )


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(get_settings().rate_limit_auth)
async def change_password_endpoint(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    body: PasswordChange,
) -> None:
    """Change password, bump token_version, and revoke all refresh tokens."""
    await change_password(
        db=db,
        user=current_user,
        payload=body,
        response=response,
    )


@router.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(get_settings().rate_limit_auth)
async def register(
    request: Request,
    response: Response,
    db: DbSession,
    _: Superuser,
    body: UserCreate,
) -> UserPublic:
    user = await register_user(db=db, payload=body)
    return UserPublic.model_validate(user)


@router.get("/me", response_model=UserPublic)
@limiter.limit(get_settings().rate_limit_default)
async def me(
    request: Request,
    response: Response,
    current_user: CurrentUser,
) -> UserPublic:
    return UserPublic.model_validate(current_user)


@router.patch("/me", response_model=UserPublic)
@limiter.limit(get_settings().rate_limit_auth)
async def update_me(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    body: ProfileUpdate,
) -> UserPublic:
    """Update the signed-in user's name and email."""
    user = await update_profile(db=db, user=current_user, payload=body)
    return UserPublic.model_validate(user)
