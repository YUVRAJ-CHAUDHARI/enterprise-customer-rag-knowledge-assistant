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
    suffix = Path(filename).suffix.lower()
    if not content:
        raise ValueError("The uploaded document is empty")
    if suffix == ".pdf":
        try:
            reader = PdfReader(BytesIO(content), strict=True)
            if reader.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported")
            if len(reader.pages) > 250:
                raise ValueError("PDF exceeds the 250-page ingestion limit")
            pages = [ExtractedPage((page.extract_text() or "").strip(), i + 1)
                     for i, page in enumerate(reader.pages)]
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("The PDF could not be parsed") from exc
        if not any(page.text for page in pages):
            try:
                from pdf2image import convert_from_bytes
                import pytesseract
                images = convert_from_bytes(content, dpi=200, first_page=1, last_page=250)
                pages = [ExtractedPage(pytesseract.image_to_string(image).strip(), index + 1)
                         for index, image in enumerate(images)]
            except Exception as exc:
                raise ValueError("Scanned PDF requires OCR dependencies (Tesseract and Poppler)") from exc
        if not any(page.text for page in pages):
            raise ValueError("No readable text found in PDF after OCR")
        return pages
    if suffix == ".docx":
        try:
            document = DocxDocument(BytesIO(content))
            output: list[ExtractedPage] = []
            section: str | None = None
            for paragraph in document.paragraphs:
                value = paragraph.text.strip()
                if not value:
                    continue
                if paragraph.style and paragraph.style.name.lower().startswith("heading"):
                    section = value
                output.append(ExtractedPage(value, None, section))
            for table in document.tables:
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    if any(cells):
                        output.append(ExtractedPage(" | ".join(cells), None, section))
        except Exception as exc:
            raise ValueError("The DOCX could not be parsed") from exc
        if not output:
            raise ValueError("No extractable text found in DOCX")
        return output
    raise ValueError("Unsupported file type. Upload a .pdf or .docx file")
