from __future__ import annotations

from dataclasses import dataclass

from app.services.parsing import ParsedBlock

# Rough token proxy: ~4 chars/token. Keep chunks RAG-friendly.
MAX_CHARS = 1800
OVERLAP_CHARS = 200


@dataclass
class TextChunk:
    content: str
    section_label: str
    is_table: bool
    chunk_index: int


def chunk_blocks(blocks: list[ParsedBlock]) -> list[TextChunk]:
    chunks: list[TextChunk] = []
    index = 0
    for block in blocks:
        text = block.text.strip()
        if not text:
            continue
        if block.is_table or len(text) <= MAX_CHARS:
            chunks.append(
                TextChunk(
                    content=text,
                    section_label=block.section_label,
                    is_table=block.is_table,
                    chunk_index=index,
                )
            )
            index += 1
            continue
        start = 0
        while start < len(text):
            end = min(len(text), start + MAX_CHARS)
            piece = text[start:end].strip()
            if piece:
                chunks.append(
                    TextChunk(
                        content=piece,
                        section_label=block.section_label,
                        is_table=False,
                        chunk_index=index,
                    )
                )
                index += 1
            if end >= len(text):
                break
            start = max(end - OVERLAP_CHARS, start + 1)
    return chunks
