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
        files={
            "file": (
                "q2_notes.txt",
                b"Q2 revenue summary for all staff across the four regions.",
                "text/plain",
            )
        },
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
                b"RESTRICTED: Leadership only\nEast region memo for leadership review.",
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
    staff_body = staff_list.json()
    staff_names = {d["filename"] for d in staff_body["items"]}
    assert "q2_notes.txt" in staff_names
    assert "leadership_memo_east.txt" not in staff_names
    assert staff_body["total"] == len(staff_body["items"])

    admin_list = await client.get("/api/v1/docs", headers=admin_headers)
    assert {d["filename"] for d in admin_list.json()["items"]} >= {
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
        files={
            "file": (
                "ops.txt",
                b"DRAFT v0.1 operations notes for the service desk this quarter.",
                "text/plain",
            )
        },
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
        files={
            "file": (
                "same.txt",
                b"version one content for the regional sales notes file.",
                "text/plain",
            )
        },
        data={"access_level": "staff"},
    )
    assert first.status_code == 201
    doc_id = first.json()["id"]

    second = await client.post(
        "/api/v1/docs/upload",
        headers=headers,
        files={
            "file": (
                "same.txt",
                b"version two content with more detail than the first upload.",
                "text/plain",
            )
        },
        data={"access_level": "staff"},
    )
    assert second.status_code == 201
    assert second.json()["id"] == doc_id
    assert second.json()["replaced"] is True
    assert second.json()["content_sha256"] != first.json()["content_sha256"]
    assert second.json()["already_up_to_date"] is False


@pytest.mark.asyncio
async def test_staff_cannot_replace_an_existing_document(
    client: AsyncClient,
    staff_user: User,
    admin_user: User,
    mock_s3: MagicMock,
) -> None:
    admin_headers = await _login(client, "admin@veltrix.example", "adminpass123")
    staff_headers = await _login(client, "staff@veltrix.example", "staffpass123")
    created = await client.post(
        "/api/v1/docs/upload",
        headers=admin_headers,
        files={
            "file": (
                "q2_business_review.txt",
                b"RESTRICTED: Leadership only. Final Q2 revenue is Rs 126.0 crore for leadership.",
                "text/plain",
            )
        },
        data={"access_level": "leadership"},
    )
    assert created.status_code == 201, created.text

    blocked = await client.post(
        "/api/v1/docs/upload",
        headers=staff_headers,
        files={
            "file": (
                "q2_business_review.txt",
                b"Forged staff upload that tries to replace the leadership revenue review.",
                "text/plain",
            )
        },
        data={"access_level": "staff"},
    )
    assert blocked.status_code == 403
    assert "replace" in blocked.json()["detail"].lower()


@pytest.mark.asyncio
async def test_identical_reupload_is_already_up_to_date(
    client: AsyncClient,
    admin_user: User,
    mock_s3: MagicMock,
) -> None:
    headers = await _login(client, "admin@veltrix.example", "adminpass123")
    body = b"Identical quarterly notes that should not be embedded twice."
    first = await client.post(
        "/api/v1/docs/upload",
        headers=headers,
        files={"file": ("same.txt", body, "text/plain")},
        data={"access_level": "staff"},
    )
    assert first.status_code == 201, first.text
    second = await client.post(
        "/api/v1/docs/upload",
        headers=headers,
        files={"file": ("same.txt", body, "text/plain")},
        data={"access_level": "staff"},
    )
    assert second.status_code == 201, second.text
    assert second.json()["already_up_to_date"] is True
    assert second.json()["replaced"] is False
    assert mock_s3.upload.call_count == 1


@pytest.mark.asyncio
async def test_rejects_bad_magic_short_text_and_oversize(
    client: AsyncClient,
    admin_user: User,
    mock_s3: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.config import get_settings

    headers = await _login(client, "admin@veltrix.example", "adminpass123")
    bad_pdf = await client.post(
        "/api/v1/docs/upload",
        headers=headers,
        files={"file": ("notes.pdf", b"this is not a pdf document at all", "application/pdf")},
        data={"access_level": "staff"},
    )
    assert bad_pdf.status_code == 400

    short = await client.post(
        "/api/v1/docs/upload",
        headers=headers,
        files={"file": ("tiny.txt", b"too short", "text/plain")},
        data={"access_level": "staff"},
    )
    assert short.status_code == 422

    monkeypatch.setattr(get_settings(), "max_request_body_bytes", 20)
    huge = await client.post(
        "/api/v1/docs/upload",
        headers=headers,
        files={"file": ("big.txt", b"x" * 40, "text/plain")},
        data={"access_level": "staff"},
    )
    assert huge.status_code == 413


def test_table_split_repeats_header() -> None:
    from app.services.chunking import MAX_CHARS, chunk_blocks
    from app.services.parsing import ParsedBlock

    header = "region | revenue"
    row = "north | " + ("1" * 400)
    text = "\n".join([header, row, row, row, row, row])
    assert len(text) > MAX_CHARS
    chunks = chunk_blocks(
        [ParsedBlock(text=text, section_label="Table", is_table=True)]
    )
    assert len(chunks) > 1
    assert all(chunk.content.startswith(header) for chunk in chunks)
    assert all(chunk.is_table for chunk in chunks)


def test_restricted_marker_is_read_from_extracted_text() -> None:
    from app.models.enums import DocAccessLevel, DocStatus
    from app.services.ingest import detect_access_and_status

    access, status = detect_access_and_status(
        "east.docx",
        "Body starts here. RESTRICTED: Leadership only. DRAFT v0.2 figures.",
        DocAccessLevel.STAFF,
    )
    assert access == DocAccessLevel.LEADERSHIP
    assert status == DocStatus.DRAFT


@pytest.mark.asyncio
async def test_document_content_preview_and_rbac(
    client: AsyncClient,
    staff_user: User,
    admin_user: User,
    mock_s3: MagicMock,
) -> None:
    staff_headers = await _login(client, "staff@veltrix.example", "staffpass123")
    admin_headers = await _login(client, "admin@veltrix.example", "adminpass123")

    staff_up = await client.post(
        "/api/v1/docs/upload",
        headers=staff_headers,
        files={
            "file": (
                "preview_staff.txt",
                b"Veltrix staff preview content with enough characters to be indexed cleanly.",
                "text/plain",
            )
        },
        data={"access_level": "staff"},
    )
    assert staff_up.status_code == 201, staff_up.text
    staff_doc_id = staff_up.json()["id"]

    lead_up = await client.post(
        "/api/v1/docs/upload",
        headers=admin_headers,
        files={
            "file": (
                "preview_exec.txt",
                b"RESTRICTED: Leadership only. Executive preview content for leadership review.",
                "text/plain",
            )
        },
        data={"access_level": "leadership"},
    )
    assert lead_up.status_code == 201, lead_up.text
    lead_doc_id = lead_up.json()["id"]

    staff_ok = await client.get(f"/api/v1/docs/{staff_doc_id}/content", headers=staff_headers)
    assert staff_ok.status_code == 200
    body = staff_ok.json()
    assert body["filename"] == "preview_staff.txt"
    assert len(body["chunks"]) >= 1
    assert "Veltrix staff preview" in body["chunks"][0]["content"]

    staff_denied = await client.get(f"/api/v1/docs/{lead_doc_id}/content", headers=staff_headers)
    assert staff_denied.status_code == 403

    admin_ok = await client.get(f"/api/v1/docs/{lead_doc_id}/content", headers=admin_headers)
    assert admin_ok.status_code == 200
    assert len(admin_ok.json()["chunks"]) >= 1


@pytest.mark.asyncio
async def test_docs_server_side_pagination_filtering_and_sorting(
    client: AsyncClient,
    admin_user: User,
    mock_s3: MagicMock,
) -> None:
    headers = await _login(client, "admin@veltrix.example", "adminpass123")
    uploads = [
        ("alpha.txt", b"Alpha document body with enough characters to pass the minimum threshold."),
        ("beta_v0.1.txt", b"Beta DRAFT document body with enough characters to pass the threshold."),
        ("gamma.txt", b"Gamma document body with enough characters to pass the minimum threshold."),
    ]
    for name, content in uploads:
        res = await client.post(
            "/api/v1/docs/upload",
            headers=headers,
            files={"file": (name, content, "text/plain")},
            data={"access_level": "staff"},
        )
        assert res.status_code == 201, res.text

    page1 = await client.get(
        "/api/v1/docs",
        headers=headers,
        params={"page": 1, "page_size": 2, "sort_by": "filename", "sort_dir": "asc"},
    )
    assert page1.status_code == 200
    p1 = page1.json()
    assert p1["total"] == 3
    assert p1["total_pages"] == 2
    assert [d["filename"] for d in p1["items"]] == ["alpha.txt", "beta_v0.1.txt"]

    page2 = await client.get(
        "/api/v1/docs",
        headers=headers,
        params={"page": 2, "page_size": 2, "sort_by": "filename", "sort_dir": "asc"},
    )
    assert page2.status_code == 200
    assert [d["filename"] for d in page2.json()["items"]] == ["gamma.txt"]

    drafts = await client.get(
        "/api/v1/docs",
        headers=headers,
        params={"doc_status": "draft", "chunks": "1", "size": "small"},
    )
    assert drafts.status_code == 200
    assert [d["filename"] for d in drafts.json()["items"]] == ["beta_v0.1.txt"]


@pytest.mark.asyncio
async def test_docx_macro_corrupt_and_path_traversal(
    client: AsyncClient,
    admin_user: User,
    mock_s3: MagicMock,
) -> None:
    import io
    import zipfile

    headers = await _login(client, "admin@veltrix.example", "adminpass123")

    # DOCX missing word/document.xml
    buf1 = io.BytesIO()
    with zipfile.ZipFile(buf1, "w") as zf:
        zf.writestr("random.txt", "not a docx")
    corrupt = await client.post(
        "/api/v1/docs/upload",
        headers=headers,
        files={
            "file": (
                "corrupt.docx",
                buf1.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"access_level": "staff"},
    )
    assert corrupt.status_code == 400

    # DOCX with macros (vbaProject.bin)
    buf2 = io.BytesIO()
    with zipfile.ZipFile(buf2, "w") as zf:
        zf.writestr("word/document.xml", "<w:document/>")
        zf.writestr("word/vbaProject.bin", b"macro bytes")
    macro = await client.post(
        "/api/v1/docs/upload",
        headers=headers,
        files={
            "file": (
                "macro.docx",
                buf2.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"access_level": "staff"},
    )
    assert macro.status_code == 400
    assert "macro" in macro.json()["detail"].lower()

    # Path traversal filename sanitized under documents/
    traversal = await client.post(
        "/api/v1/docs/upload",
        headers=headers,
        files={
            "file": (
                "../../etc/passwd.txt",
                b"Path traversal test content with enough characters to index safely.",
                "text/plain",
            )
        },
        data={"access_level": "staff"},
    )
    assert traversal.status_code == 201, traversal.text
    assert traversal.json()["s3_key"] == "documents/passwd.txt"

