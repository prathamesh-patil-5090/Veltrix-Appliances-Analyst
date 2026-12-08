from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.models.user import User


async def _login(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    res = await client.post(
        "/api/v1/auth/login/json",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.mark.asyncio
async def test_users_list_forbidden_for_staff(
    client: AsyncClient, staff_user: User, admin_user: User
) -> None:
    headers = await _login(client, "staff@veltrix.example", "staffpass123")
    res = await client.get("/api/v1/users", headers=headers)
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_users_list_and_filters_for_leadership(
    client: AsyncClient, staff_user: User, admin_user: User
) -> None:
    headers = await _login(client, "admin@veltrix.example", "adminpass123")

    all_users = await client.get("/api/v1/users", headers=headers)
    assert all_users.status_code == 200
    body = all_users.json()
    assert body["total"] == 2
    assert len(body["items"]) == 2

    staff_only = await client.get(
        "/api/v1/users", headers=headers, params={"role": "staff"}
    )
    assert [u["email"] for u in staff_only.json()["items"]] == [
        "staff@veltrix.example"
    ]

    searched = await client.get(
        "/api/v1/users", headers=headers, params={"q": "ADMIN"}
    )
    assert [u["email"] for u in searched.json()["items"]] == [
        "admin@veltrix.example"
    ]

    paged = await client.get(
        "/api/v1/users", headers=headers, params={"page": 1, "page_size": 1}
    )
    page_body = paged.json()
    assert page_body["total"] == 2
    assert len(page_body["items"]) == 1
    assert page_body["page"] == 1


@pytest.mark.asyncio
async def test_update_role_superuser_only_and_not_self(
    client: AsyncClient, staff_user: User, admin_user: User
) -> None:
    staff_headers = await _login(client, "staff@veltrix.example", "staffpass123")
    denied = await client.patch(
        f"/api/v1/users/{admin_user.id}/role",
        headers=staff_headers,
        json={"default_role": "staff"},
    )
    assert denied.status_code == 403

    admin_headers = await _login(client, "admin@veltrix.example", "adminpass123")

    self_change = await client.patch(
        f"/api/v1/users/{admin_user.id}/role",
        headers=admin_headers,
        json={"default_role": "staff"},
    )
    assert self_change.status_code == 400

    promoted = await client.patch(
        f"/api/v1/users/{staff_user.id}/role",
        headers=admin_headers,
        json={"default_role": "leadership"},
    )
    assert promoted.status_code == 200
    assert promoted.json()["default_role"] == "leadership"


@pytest.mark.asyncio
async def test_update_and_delete_user(
    client: AsyncClient, staff_user: User, admin_user: User
) -> None:
    headers = await _login(client, "admin@veltrix.example", "adminpass123")

    renamed = await client.patch(
        f"/api/v1/users/{staff_user.id}",
        headers=headers,
        json={"full_name": "Staff Analyst", "default_role": "staff"},
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["full_name"] == "Staff Analyst"

    self_delete = await client.delete(
        f"/api/v1/users/{admin_user.id}",
        headers=headers,
    )
    assert self_delete.status_code == 400

    removed = await client.delete(
        f"/api/v1/users/{staff_user.id}",
        headers=headers,
    )
    assert removed.status_code == 204

    remaining = await client.get("/api/v1/users", headers=headers)
    assert remaining.json()["total"] == 1
    assert remaining.json()["items"][0]["email"] == "admin@veltrix.example"


@pytest.mark.asyncio
async def test_dashboard_404_when_not_seeded(
    client: AsyncClient, staff_user: User
) -> None:
    headers = await _login(client, "staff@veltrix.example", "staffpass123")
    res = await client.get("/api/v1/dashboard", headers=headers)
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_dashboard_requires_auth_and_returns_seeded_figures(
    client: AsyncClient, staff_user: User, dashboard_data: None
) -> None:
    unauth = await client.get("/api/v1/dashboard")
    assert unauth.status_code == 401

    headers = await _login(client, "staff@veltrix.example", "staffpass123")
    res = await client.get("/api/v1/dashboard", headers=headers)
    assert res.status_code == 200
    body = res.json()

    assert body["role"] == "staff"
    assert [k["key"] for k in body["kpis"]] == [
        "net_revenue",
        "gross_margin",
        "units_sold",
        "service_complaints",
    ]
    assert body["kpis"][0]["display"] == "Rs 126.0 Cr"
    assert body["kpis"][0]["delta"] == "+10.5%"
    assert body["kpis"][3]["display"] == "2,210"
    assert body["kpis"][3]["delta"] == "+20.1%"
    assert body["data_trust"]["q1_restated_total_cr"] == 114.0
    assert body["data_trust"]["q1_unadjusted_total_cr"] == 120.0
    assert len(body["regional_revenue"]) == 4
    assert len(body["complaints"]) == 4
