from __future__ import annotations

import io
import re
from dataclasses import dataclass

import pdfplumber
from docx import Document as DocxDocument
from docx.table import Table as DocxTable
from docx.text.paragraph import Paragraph

MAX_PDF_PAGES = 15


class ParseLimitError(Exception):
    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


@dataclass
class ParsedBlock:
    text: str
    section_label: str = ""
    is_table: bool = False


def parse_document(filename: str, file_bytes: bytes) -> list[ParsedBlock]:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        return _parse_pdf(file_bytes)
    if lower.endswith(".docx"):
        return _parse_docx(file_bytes)
    if lower.endswith((".txt", ".md", ".markdown")):
        return _parse_text(file_bytes)
    raise ParseLimitError("Unsupported file type")


def _parse_text(file_bytes: bytes) -> list[ParsedBlock]:
    text = file_bytes.decode("utf-8", errors="replace").strip()
    if not text:
        return []
    blocks: list[ParsedBlock] = []
    section = "Document"
    buf: list[str] = []
    for line in text.splitlines():
        heading = re.match(r"^(#{1,6})\s+(.+)$", line.strip())
        if heading:
            if buf:
                blocks.append(ParsedBlock(text="\n".join(buf).strip(), section_label=section))
                buf = []
            section = heading.group(2).strip()
            continue
        buf.append(line)
    if buf:
        blocks.append(ParsedBlock(text="\n".join(buf).strip(), section_label=section))
    return [b for b in blocks if b.text]


def _parse_pdf(file_bytes: bytes) -> list[ParsedBlock]:
    blocks: list[ParsedBlock] = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        if len(pdf.pages) > MAX_PDF_PAGES:
            raise ParseLimitError(f"PDF exceeds the {MAX_PDF_PAGES} page limit")
        for page_idx, page in enumerate(pdf.pages, start=1):
            section = f"Page {page_idx}"
            tables = page.extract_tables() or []
            for table in tables:
                rows = []
                for row in table:
                    cells = [((c or "").strip()) for c in row]
                    if any(cells):
                        rows.append(" | ".join(cells))
                if rows:
                    blocks.append(
                        ParsedBlock(
                            text="\n".join(rows),
                            section_label=f"{section} · Table",
                            is_table=True,
                        )
                    )
            text = (page.extract_text() or "").strip()
            if text:
                blocks.append(ParsedBlock(text=text, section_label=section))
    return blocks


def _parse_docx(file_bytes: bytes) -> list[ParsedBlock]:
    doc = DocxDocument(io.BytesIO(file_bytes))
    blocks: list[ParsedBlock] = []
    section = "Document"
    buf: list[str] = []

    def flush() -> None:
        nonlocal buf
        text = "\n".join(buf).strip()
        if text:
            blocks.append(ParsedBlock(text=text, section_label=section))
        buf = []

    for block in doc.element.body:
        tag = block.tag.split("}")[-1]
        if tag == "p":
            para = Paragraph(block, doc)
            style = (para.style.name or "") if para.style else ""
            text = para.text.strip()
            if not text:
                continue
            if style.startswith("Heading"):
                flush()
                section = text
            else:
                buf.append(text)
        elif tag == "tbl":
            flush()
            table = DocxTable(block, doc)
            rows = []
            for row in table.rows:
                cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                if any(cells):
                    rows.append(" | ".join(cells))
            if rows:
                blocks.append(
                    ParsedBlock(
                        text="\n".join(rows),
                        section_label=f"{section} · Table",
                        is_table=True,
                    )
                )
    flush()
    return blocks
