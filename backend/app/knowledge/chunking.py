from __future__ import annotations

import re
from dataclasses import dataclass

from .documents import ExtractedPage


@dataclass(frozen=True)
class DocumentChunk:
    index: int
    content: str
    page_number: int | None
    section: str | None
    token_count: int


def chunk_pages(pages: list[ExtractedPage], chunk_size: int = 900,
                overlap: int = 150) -> list[DocumentChunk]:
    """Create bounded word-window chunks and retain source page/section metadata."""
    if chunk_size < 100 or chunk_size > 4000:
        raise ValueError("chunk_size must be between 100 and 4000 words")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")
    chunks: list[DocumentChunk] = []
    for page in pages:
        words = re.findall(r"\S+", page.text)
        if not words:
            continue
        start = 0
        while start < len(words):
            window = words[start:start + chunk_size]
            chunks.append(DocumentChunk(len(chunks), " ".join(window), page.page_number,
                                        page.section, len(window)))
            if start + chunk_size >= len(words):
                break
            start += chunk_size - overlap
    return chunks
