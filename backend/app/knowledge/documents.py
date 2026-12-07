from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader


@dataclass(frozen=True)
class ExtractedPage:
    text: str
    page_number: int | None
    section: str | None = None


def extract_document(filename: str, content: bytes) -> list[ExtractedPage]:
    """Extract text from PDF or DOCX while preserving page/paragraph provenance."""
    suffix = Path(filename).suffix.lower()
    if not content:
        raise ValueError("The uploaded document is empty")
    if suffix == ".pdf":
        try:
            reader = PdfReader(BytesIO(content), strict=True)
            if reader.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported")
            pages = [ExtractedPage((page.extract_text() or "").strip(), i + 1)
                     for i, page in enumerate(reader.pages)]
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("The PDF could not be parsed") from exc
        if not any(page.text for page in pages):
            raise ValueError("No extractable text found; OCR is not enabled")
        return pages
    if suffix == ".docx":
        try:
            document = DocxDocument(BytesIO(content))
            output: list[ExtractedPage] = []
            current_section: str | None = None
            for paragraph in document.paragraphs:
                text = paragraph.text.strip()
                if not text:
                    continue
                if paragraph.style and paragraph.style.name.lower().startswith("heading"):
                    current_section = text
                output.append(ExtractedPage(text, None, current_section))
            for table in document.tables:
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    if any(cells):
                        output.append(ExtractedPage(" | ".join(cells), None, current_section))
        except Exception as exc:
            raise ValueError("The DOCX could not be parsed") from exc
        if not output:
            raise ValueError("No extractable text found in DOCX")
        return output
    raise ValueError("Unsupported file type. Upload a .pdf or .docx file")
