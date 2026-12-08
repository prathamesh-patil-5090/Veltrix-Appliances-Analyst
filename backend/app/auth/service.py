from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.cookies import clear_refresh_cookie, set_refresh_cookie
from app.auth.jwt import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
)
from app.auth.passwords import hash_password, verify_password
from app.config import Settings, get_settings
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import TokenResponse
from app.schemas.user import PasswordChange, ProfileUpdate, UserCreate, UserPublic


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
) -> User | None:
    result = await db.execute(select(User).where(User.email == email.lower()))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


async def revoke_refresh_family(
    db: AsyncSession,
    family_id: uuid.UUID,
    *,
    at: datetime | None = None,
) -> None:
    now = at or datetime.now(UTC)
    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.family_id == family_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )


async def revoke_all_user_refresh_tokens(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    at: datetime | None = None,
) -> None:
    now = at or datetime.now(UTC)
    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )


async def bump_token_version(db: AsyncSession, user: User) -> User:
    """Invalidate all access JWTs for this user immediately."""
    user.token_version = int(user.token_version) + 1
    await db.flush()
    return user


async def issue_tokens(
    *,
    db: AsyncSession,
    user: User,
    response: Response,
    request: Request | None = None,
    settings: Settings | None = None,
    family_id: uuid.UUID | None = None,
) -> TokenResponse:
    settings = settings or get_settings()
    access_token, expires_in = create_access_token(
        user_id=user.id,
        email=user.email,
        default_role=str(user.default_role),
        is_superuser=user.is_superuser,
        token_version=user.token_version,
        settings=settings,
    )
    raw_refresh = generate_refresh_token()
    refresh = RefreshToken(
        user_id=user.id,
        family_id=family_id or uuid.uuid4(),
        token_hash=hash_refresh_token(raw_refresh),
        expires_at=datetime.now(UTC)
        + timedelta(days=settings.refresh_token_expire_days),
        user_agent=(request.headers.get("user-agent") if request else None),
        ip_address=(request.client.host if request and request.client else None),
    )
    db.add(refresh)
    await db.commit()
    set_refresh_cookie(response, raw_refresh, settings=settings)
    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserPublic.model_validate(user),
    )


async def rotate_refresh_token(
    *,
    db: AsyncSession,
    raw_token: str,
    response: Response,
    request: Request | None = None,
    settings: Settings | None = None,
) -> TokenResponse:
    settings = settings or get_settings()
    token_hash = hash_refresh_token(raw_token)
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    stored = result.scalar_one_or_none()
    now = datetime.now(UTC)

    if stored is None:
        clear_refresh_cookie(response, settings=settings)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    # Reuse of an already-rotated/revoked token → kill the whole family
    if stored.revoked_at is not None:
        await revoke_refresh_family(db, stored.family_id, at=now)
        await db.commit()
        clear_refresh_cookie(response, settings=settings)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected",
        )

    expires_at = stored.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        stored.revoked_at = now
        await db.commit()
        clear_refresh_cookie(response, settings=settings)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired",
        )

    user_result = await db.execute(select(User).where(User.id == stored.user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        await revoke_refresh_family(db, stored.family_id, at=now)
        await db.commit()
        clear_refresh_cookie(response, settings=settings)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User inactive or missing",
        )

    stored.revoked_at = now
    return await issue_tokens(
        db=db,
        user=user,
        response=response,
        request=request,
        settings=settings,
        family_id=stored.family_id,
    )


async def revoke_refresh_token(
    *,
    db: AsyncSession,
    raw_token: str | None,
    response: Response,
    settings: Settings | None = None,
) -> None:
    """Logout current device: revoke this refresh token only."""
    settings = settings or get_settings()
    if raw_token:
        token_hash = hash_refresh_token(raw_token)
        result = await db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        stored = result.scalar_one_or_none()
        if stored is not None and stored.revoked_at is None:
            stored.revoked_at = datetime.now(UTC)
            await db.commit()
    clear_refresh_cookie(response, settings=settings)


async def logout_all_sessions(
    *,
    db: AsyncSession,
    user: User,
    response: Response,
    settings: Settings | None = None,
) -> None:
    """Revoke all refresh tokens and bump token_version (all devices)."""
    settings = settings or get_settings()
    await revoke_all_user_refresh_tokens(db, user.id)
    await bump_token_version(db, user)
    await db.commit()
    clear_refresh_cookie(response, settings=settings)


async def change_password(
    *,
    db: AsyncSession,
    user: User,
    payload: PasswordChange,
    response: Response,
    settings: Settings | None = None,
) -> None:
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different",
        )
    user.password_hash = hash_password(payload.new_password)
    await revoke_all_user_refresh_tokens(db, user.id)
    await bump_token_version(db, user)
    await db.commit()
    clear_refresh_cookie(response, settings=settings or get_settings())


async def update_profile(
    *,
    db: AsyncSession,
    user: User,
    payload: ProfileUpdate,
) -> User:
    """Update the signed-in user's name and email."""
    full_name = payload.full_name.strip()
    if not full_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Full name is required",
        )

    email = payload.email.lower()
    if email != user.email:
        taken = await db.execute(select(User.id).where(User.email == email))
        if taken.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered",
            )
        user.email = email

    user.full_name = full_name
    await db.commit()
    await db.refresh(user)
    return user


async def register_user(
    *,
    db: AsyncSession,
    payload: UserCreate,
) -> User:
    email = payload.email.lower()
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )
    user = User(
        email=email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        default_role=payload.default_role,
        is_superuser=payload.is_superuser,
        is_active=True,
        token_version=1,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user
