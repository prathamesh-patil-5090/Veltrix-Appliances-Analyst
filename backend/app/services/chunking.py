from __future__ import annotations

import re
from dataclasses import dataclass

from app.services.parsing import ParsedBlock

# ~450 tokens. Overlap is about 11% of the window.
MAX_CHARS = 1800
OVERLAP_CHARS = 200
MAX_CHUNKS = 200
_BLANK_RUN = re.compile(r"\n{3,}")


@dataclass
class TextChunk:
    content: str
    section_label: str
    is_table: bool
    chunk_index: int


def normalize_text(text: str) -> str:
    text = text.replace("\x00", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _BLANK_RUN.sub("\n\n", text)
    return text.strip()


def chunk_blocks(blocks: list[ParsedBlock]) -> list[TextChunk]:
    chunks: list[TextChunk] = []
    for block in blocks:
        text = normalize_text(block.text)
        if not text:
            continue
        if block.is_table:
            chunks.extend(_split_table(text, block.section_label, len(chunks)))
            continue
        if len(text) <= MAX_CHARS:
            chunks.append(
                TextChunk(
                    content=text,
                    section_label=block.section_label,
                    is_table=False,
                    chunk_index=len(chunks),
                )
            )
            continue
        start = 0
        while start < len(text):
            end = min(len(text), start + MAX_CHARS)
            piece = text[start:end].strip()
            if piece:
                chunks.append(
                    TextChunk(
                        content=piece[:MAX_CHARS],
                        section_label=block.section_label,
                        is_table=False,
                        chunk_index=len(chunks),
                    )
                )
            if end >= len(text):
                break
            start = max(end - OVERLAP_CHARS, start + 1)
    return chunks


def _split_table(text: str, section: str, start_index: int) -> list[TextChunk]:
    """Split between rows. Every sub-chunk repeats the header row."""
    rows = [row.strip() for row in text.split("\n") if row.strip()]
    if not rows:
        return []
    header = rows[0][:MAX_CHARS]
    body = rows[1:]
    if not body:
        return [
            TextChunk(
                content=header,
                section_label=section,
                is_table=True,
                chunk_index=start_index,
            )
        ]

    room = max(1, MAX_CHARS - len(header) - 1)
    pieces: list[list[str]] = []
    current = [header]
    for row in body:
        row = row[:room]
        trial = "\n".join(current + [row])
        if len(trial) > MAX_CHARS and len(current) > 1:
            pieces.append(current)
            current = [header, row]
        else:
            current.append(row)
    pieces.append(current)

    return [
        TextChunk(
            content="\n".join(rows_in_piece)[:MAX_CHARS],
            section_label=section,
            is_table=True,
            chunk_index=start_index + offset,
        )
        for offset, rows_in_piece in enumerate(pieces)
    ]
