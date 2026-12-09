"""Upload validation: size, extension allowlist, and file-structure checks.

A matching extension is not enough. The bytes must look like the format we
parse, and we never execute PDF actions or DOCX macros.
"""

from __future__ import annotations

import io
import zipfile

from fastapi import UploadFile

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
DOCX_UNCOMPRESSED_CAP = 50 * 1024 * 1024


class UploadRejected(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def _extension(filename: str) -> str:
    lower = filename.lower().strip()
    dot = lower.rfind(".")
    if dot < 0:
        return ""
    return lower[dot:]


def validate_upload(filename: str, data: bytes) -> str:
    """Return a sniffed content type, or raise UploadRejected."""
    if not filename or not filename.strip():
        raise UploadRejected(400, "Filename is required")
    ext = _extension(filename)
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadRejected(400, "Only .pdf, .docx, .txt, and .md files are allowed")
    if not data:
        raise UploadRejected(400, "Empty file")

    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise UploadRejected(400, "File is not a valid PDF")
        return "application/pdf"

    if ext == ".docx":
        _validate_docx(data)
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    if b"\x00" in data:
        raise UploadRejected(400, "Text file contains binary data")
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UploadRejected(400, "Text file is not valid UTF-8") from exc
    return "text/markdown" if ext == ".md" else "text/plain"


def _validate_docx(data: bytes) -> None:
    if not data.startswith(b"PK"):
        raise UploadRejected(400, "File is not a valid DOCX")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            if "word/document.xml" not in names:
                raise UploadRejected(400, "DOCX is missing word/document.xml")
            if any(name.endswith("vbaProject.bin") for name in names):
                raise UploadRejected(400, "DOCX macros are not allowed")
            uncompressed = sum(info.file_size for info in archive.infolist())
    except UploadRejected:
        raise
    except zipfile.BadZipFile as exc:
        raise UploadRejected(400, "File is not a valid DOCX") from exc
    if uncompressed > DOCX_UNCOMPRESSED_CAP:
        raise UploadRejected(400, "DOCX uncompressed size is too large")


async def read_upload_limited(upload: UploadFile, max_bytes: int) -> bytes:
    """Read the upload in chunks and stop once it exceeds max_bytes."""
    parts: list[bytes] = []
    total = 0
    while True:
        piece = await upload.read(64 * 1024)
        if not piece:
            break
        total += len(piece)
        if total > max_bytes:
            raise UploadRejected(413, "File too large")
        parts.append(piece)
    return b"".join(parts)
