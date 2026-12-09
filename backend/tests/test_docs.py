from __future__ import annotations

from unittest.mock import MagicMock, patch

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


@pytest.fixture
def mock_s3():
    with (
        patch("app.services.ingest.upload_file_to_s3", return_value="documents/note.txt") as up,
        patch("app.services.ingest.delete_file_from_s3") as delete,
        patch(
            "app.routers.docs.get_presigned_download_url",
            return_value="https://example.test/presigned",
        ) as signed,
    ):
        yield MagicMock(upload=up, delete=delete, signed=signed)


@pytest.mark.asyncio
async def test_upload_list_rbac_and_download(
    client: AsyncClient,
    staff_user: User,
    admin_user: User,
    mock_s3: MagicMock,
) -> None:
    staff_headers = await _login(client, "staff@veltrix.example", "staffpass123")
    admin_headers = await _login(client, "admin@veltrix.example", "adminpass123")

    staff_doc = await client.post(
        "/api/v1/docs/upload",
        headers=staff_headers,
        files={"file": ("q2_notes.txt", b"Q2 revenue summary for all staff.", "text/plain")},
        data={"access_level": "staff"},
    )
    assert staff_doc.status_code == 201, staff_doc.text
    assert staff_doc.json()["chunk_count"] >= 1
    assert staff_doc.json()["access_level"] == "staff"

    restricted = await client.post(
        "/api/v1/docs/upload",
        headers=admin_headers,
        files={
            "file": (
                "leadership_memo_east.txt",
                b"RESTRICTED: Leadership only\nEast region memo.",
                "text/plain",
            )
        },
        data={"access_level": "staff"},
    )
    assert restricted.status_code == 201, restricted.text
    assert restricted.json()["access_level"] == "leadership"
    leadership_id = restricted.json()["id"]

    staff_list = await client.get("/api/v1/docs", headers=staff_headers)
    assert staff_list.status_code == 200
    staff_names = {d["filename"] for d in staff_list.json()}
    assert "q2_notes.txt" in staff_names
    assert "leadership_memo_east.txt" not in staff_names

    admin_list = await client.get("/api/v1/docs", headers=admin_headers)
    assert {d["filename"] for d in admin_list.json()} >= {
        "q2_notes.txt",
        "leadership_memo_east.txt",
    }

    denied = await client.get(
        f"/api/v1/docs/{leadership_id}/download",
        headers=staff_headers,
    )
    assert denied.status_code == 403

    ok = await client.get(
        f"/api/v1/docs/{leadership_id}/download",
        headers=admin_headers,
    )
    assert ok.status_code == 200
    assert ok.json()["url"].startswith("https://")


@pytest.mark.asyncio
async def test_patch_and_delete_leadership_only(
    client: AsyncClient,
    staff_user: User,
    admin_user: User,
    mock_s3: MagicMock,
) -> None:
    staff_headers = await _login(client, "staff@veltrix.example", "staffpass123")
    admin_headers = await _login(client, "admin@veltrix.example", "adminpass123")

    created = await client.post(
        "/api/v1/docs/upload",
        headers=admin_headers,
        files={"file": ("ops.txt", b"DRAFT v0.1 operations notes", "text/plain")},
        data={"access_level": "staff"},
    )
    assert created.status_code == 201, created.text
    doc_id = created.json()["id"]
    assert created.json()["doc_status"] == "draft"

    denied_patch = await client.patch(
        f"/api/v1/docs/{doc_id}",
        headers=staff_headers,
        json={"doc_status": "final"},
    )
    assert denied_patch.status_code == 403

    patched = await client.patch(
        f"/api/v1/docs/{doc_id}",
        headers=admin_headers,
        json={"doc_status": "final", "access_level": "leadership"},
    )
    assert patched.status_code == 200
    assert patched.json()["doc_status"] == "final"
    assert patched.json()["access_level"] == "leadership"

    denied_delete = await client.delete(
        f"/api/v1/docs/{doc_id}",
        headers=staff_headers,
    )
    assert denied_delete.status_code == 403

    deleted = await client.delete(
        f"/api/v1/docs/{doc_id}",
        headers=admin_headers,
    )
    assert deleted.status_code == 204
    mock_s3.delete.assert_called()


@pytest.mark.asyncio
async def test_reupload_replaces_chunks(
    client: AsyncClient,
    admin_user: User,
    mock_s3: MagicMock,
) -> None:
    headers = await _login(client, "admin@veltrix.example", "adminpass123")
    first = await client.post(
        "/api/v1/docs/upload",
        headers=headers,
        files={"file": ("same.txt", b"version one content", "text/plain")},
        data={"access_level": "staff"},
    )
    assert first.status_code == 201
    doc_id = first.json()["id"]

    second = await client.post(
        "/api/v1/docs/upload",
        headers=headers,
        files={"file": ("same.txt", b"version two content with more detail", "text/plain")},
        data={"access_level": "staff"},
    )
    assert second.status_code == 201
    assert second.json()["id"] == doc_id
    assert second.json()["replaced"] is True
    assert second.json()["content_sha256"] != first.json()["content_sha256"]
