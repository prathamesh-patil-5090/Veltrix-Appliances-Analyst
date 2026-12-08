from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import delete, func, or_, select

from app.auth.deps import DbSession, Superuser, require_roles
from app.auth.passwords import hash_password
from app.auth.service import bump_token_version, revoke_all_user_refresh_tokens
from app.config import get_settings
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.user import RoleUpdate, UserListPage, UserPublic, UserUpdate
from app.security import limiter

router = APIRouter(prefix="/api/v1/users", tags=["users"])

# Authorization is always enforced from the DB user, never from client headers.
LeadershipUser = Annotated[User, Depends(require_roles(UserRole.LEADERSHIP))]


def _apply_user_filters(stmt, q: str | None, role: UserRole | None):
    if q and q.strip():
        needle = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(User.email.ilike(needle), User.full_name.ilike(needle))
        )
    if role is not None:
        stmt = stmt.where(User.default_role == role.value)
    return stmt


@router.get("", response_model=UserListPage)
@limiter.limit(get_settings().rate_limit_default)
async def list_users(
    request: Request,
    response: Response,
    db: DbSession,
    _: LeadershipUser,
    q: str | None = None,
    role: UserRole | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
) -> UserListPage:
    """List users (leadership / superuser only), with optional search, role filter, and pages."""
    count_stmt = _apply_user_filters(select(func.count()).select_from(User), q, role)
    total = int((await db.execute(count_stmt)).scalar_one())

    stmt = _apply_user_filters(
        select(User).order_by(User.created_at.desc(), User.email),
        q,
        role,
    )
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    items = [UserPublic.model_validate(u) for u in result.scalars().all()]
    return UserListPage(items=items, total=total, page=page, page_size=page_size)


@router.patch("/{user_id}/role", response_model=UserPublic)
@limiter.limit(get_settings().rate_limit_auth)
async def update_user_role(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: Superuser,
    user_id: UUID,
    body: RoleUpdate,
) -> UserPublic:
    """Change a user's default role (superuser only)."""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own role",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    user.default_role = body.default_role
    await db.commit()
    await db.refresh(user)
    return UserPublic.model_validate(user)


@router.patch("/{user_id}", response_model=UserPublic)
@limiter.limit(get_settings().rate_limit_auth)
async def update_user(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: Superuser,
    user_id: UUID,
    body: UserUpdate,
) -> UserPublic:
    """Edit a user's profile (superuser only). Uses the UserUpdate model."""
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No changes submitted",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    is_self = user_id == current_user.id
    if is_self and body.default_role is not None and body.default_role != user.default_role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own role",
        )
    if is_self and body.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account",
        )

    if body.email is not None:
        email = body.email.lower()
        if email != user.email:
            taken = await db.execute(select(User.id).where(User.email == email))
            if taken.scalar_one_or_none() is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email already registered",
                )
            user.email = email

    if body.full_name is not None:
        user.full_name = body.full_name.strip()
    if body.default_role is not None:
        user.default_role = body.default_role
    if body.is_active is not None:
        user.is_active = body.is_active

    revoke_sessions = body.password is not None or body.is_active is False
    if body.password is not None:
        user.password_hash = hash_password(body.password)
    if revoke_sessions:
        await revoke_all_user_refresh_tokens(db, user.id)
        await bump_token_version(db, user)

    await db.commit()
    await db.refresh(user)
    return UserPublic.model_validate(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(get_settings().rate_limit_auth)
async def delete_user(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: Superuser,
    user_id: UUID,
) -> None:
    """Delete a user (superuser only). Related rows cascade in Postgres."""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own account",
        )

    result = await db.execute(select(User.id).where(User.id == user_id))
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    await db.execute(delete(User).where(User.id == user_id))
    await db.commit()
