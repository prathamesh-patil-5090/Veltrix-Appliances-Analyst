from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.refresh_token import RefreshToken
from app.models.user import User


@pytest.mark.asyncio
async def test_login_and_me(client: AsyncClient, admin_user: User) -> None:
    login = await client.post(
        "/api/v1/auth/login/json",
        json={"email": "admin@veltrix.example", "password": "adminpass123"},
    )
    assert login.status_code == 200, login.text
    body = login.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["user"]["email"] == "admin@veltrix.example"
    assert get_settings().refresh_cookie_name in login.cookies

    me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["id"] == str(admin_user.id)


@pytest.mark.asyncio
async def test_refresh_rotates_token(client: AsyncClient, admin_user: User) -> None:
    login = await client.post(
        "/api/v1/auth/login/json",
        json={"email": "admin@veltrix.example", "password": "adminpass123"},
    )
    assert login.status_code == 200
    old_refresh = login.cookies.get(get_settings().refresh_cookie_name)
    assert old_refresh

    refresh = await client.post("/api/v1/auth/refresh")
    assert refresh.status_code == 200, refresh.text
    new_refresh = refresh.cookies.get(get_settings().refresh_cookie_name)
    assert new_refresh
    assert new_refresh != old_refresh

    # Reuse of old refresh must be rejected
    client.cookies.set(
        get_settings().refresh_cookie_name,
        old_refresh,
        path=get_settings().refresh_cookie_path,
    )
    reused = await client.post("/api/v1/auth/refresh")
    assert reused.status_code == 401
    assert reused.json()["detail"] == "Refresh token reuse detected"


@pytest.mark.asyncio
async def test_refresh_reuse_revokes_family(
    client: AsyncClient,
    admin_user: User,
    db_session: AsyncSession,
) -> None:
    login = await client.post(
        "/api/v1/auth/login/json",
        json={"email": "admin@veltrix.example", "password": "adminpass123"},
    )
    assert login.status_code == 200
    old_refresh = login.cookies.get(get_settings().refresh_cookie_name)

    refresh = await client.post("/api/v1/auth/refresh")
    assert refresh.status_code == 200
    current_refresh = refresh.cookies.get(get_settings().refresh_cookie_name)
    assert current_refresh

    # Attacker replays the old token → family wipe
    client.cookies.set(
        get_settings().refresh_cookie_name,
        old_refresh,
        path=get_settings().refresh_cookie_path,
    )
    reused = await client.post("/api/v1/auth/refresh")
    assert reused.status_code == 401

    # Legitimate current refresh in that family must also be dead
    client.cookies.set(
        get_settings().refresh_cookie_name,
        current_refresh,
        path=get_settings().refresh_cookie_path,
    )
    after_reuse = await client.post("/api/v1/auth/refresh")
    assert after_reuse.status_code == 401

    result = await db_session.execute(
        select(RefreshToken).where(RefreshToken.user_id == admin_user.id)
    )
    tokens = result.scalars().all()
    assert tokens
    assert all(t.revoked_at is not None for t in tokens)
    assert len({t.family_id for t in tokens}) == 1


@pytest.mark.asyncio
async def test_logout_revokes_refresh(client: AsyncClient, admin_user: User) -> None:
    login = await client.post(
        "/api/v1/auth/login/json",
        json={"email": "admin@veltrix.example", "password": "adminpass123"},
    )
    assert login.status_code == 200

    logout = await client.post("/api/v1/auth/logout")
    assert logout.status_code == 204

    refresh = await client.post("/api/v1/auth/refresh")
    assert refresh.status_code == 401


@pytest.mark.asyncio
async def test_change_password_invalidates_access_and_refresh(
    client: AsyncClient,
    admin_user: User,
    db_session: AsyncSession,
) -> None:
    login = await client.post(
        "/api/v1/auth/login/json",
        json={"email": "admin@veltrix.example", "password": "adminpass123"},
    )
    assert login.status_code == 200
    access = login.json()["access_token"]

    changed = await client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {access}"},
        json={
            "current_password": "adminpass123",
            "new_password": "adminpass456",
        },
    )
    assert changed.status_code == 204

    me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access}"},
    )
    assert me.status_code == 401

    refresh = await client.post("/api/v1/auth/refresh")
    assert refresh.status_code == 401

    await db_session.refresh(admin_user)
    assert admin_user.token_version == 2

    relogin = await client.post(
        "/api/v1/auth/login/json",
        json={"email": "admin@veltrix.example", "password": "adminpass456"},
    )
    assert relogin.status_code == 200


@pytest.mark.asyncio
async def test_logout_all_bumps_token_version(
    client: AsyncClient,
    admin_user: User,
    db_session: AsyncSession,
) -> None:
    login = await client.post(
        "/api/v1/auth/login/json",
        json={"email": "admin@veltrix.example", "password": "adminpass123"},
    )
    assert login.status_code == 200
    access = login.json()["access_token"]

    logout_all = await client.post(
        "/api/v1/auth/logout-all",
        headers={"Authorization": f"Bearer {access}"},
    )
    assert logout_all.status_code == 204

    me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access}"},
    )
    assert me.status_code == 401

    await db_session.refresh(admin_user)
    assert admin_user.token_version == 2


@pytest.mark.asyncio
async def test_register_requires_superuser(
    client: AsyncClient,
    staff_user: User,
    admin_user: User,
) -> None:
    staff_login = await client.post(
        "/api/v1/auth/login/json",
        json={"email": "staff@veltrix.example", "password": "staffpass123"},
    )
    assert staff_login.status_code == 200
    staff_token = staff_login.json()["access_token"]

    denied = await client.post(
        "/api/v1/auth/register",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "email": "new@veltrix.example",
            "password": "newpass123",
            "full_name": "New User",
            "default_role": "staff",
        },
    )
    assert denied.status_code == 403

    admin_login = await client.post(
        "/api/v1/auth/login/json",
        json={"email": "admin@veltrix.example", "password": "adminpass123"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]

    created = await client.post(
        "/api/v1/auth/register",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "email": "new@veltrix.example",
            "password": "newpass123",
            "full_name": "New User",
            "default_role": "staff",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["email"] == "new@veltrix.example"
    assert created.json()["is_superuser"] is False


@pytest.mark.asyncio
async def test_update_own_profile_name_and_email(
    client: AsyncClient,
    staff_user: User,
    admin_user: User,
) -> None:
    login = await client.post(
        "/api/v1/auth/login/json",
        json={"email": "staff@veltrix.example", "password": "staffpass123"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    updated = await client.patch(
        "/api/v1/auth/me",
        headers=headers,
        json={"full_name": "Staff Analyst", "email": "analyst@veltrix.example"},
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["full_name"] == "Staff Analyst"
    assert body["email"] == "analyst@veltrix.example"

    conflict = await client.patch(
        "/api/v1/auth/me",
        headers=headers,
        json={"full_name": "Staff Analyst", "email": "admin@veltrix.example"},
    )
    assert conflict.status_code == 409


@pytest.mark.asyncio
async def test_oauth2_form_login(client: AsyncClient, admin_user: User) -> None:
    login = await client.post(
        "/api/v1/auth/login",
        data={"username": "admin@veltrix.example", "password": "adminpass123"},
    )
    assert login.status_code == 200, login.text
    assert "access_token" in login.json()
