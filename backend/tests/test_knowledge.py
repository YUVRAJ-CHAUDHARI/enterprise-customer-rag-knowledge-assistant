from io import BytesIO

import pytest
from docx import Document
from reportlab.pdfgen import canvas

from app.knowledge.chunking import chunk_pages
from app.knowledge.documents import ExtractedPage, extract_document
from app.knowledge.pipeline import KnowledgePipeline
from app.knowledge.retrieval import hybrid_search


class FakeEmbedder:
    def embed(self, texts):
        return [[1.0, 0.0] if "sso" in text.lower() else [0.0, 1.0] for text in texts]


def pdf_bytes(text="Configure SSO from the admin security settings."):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, text)
    pdf.save()
    return buffer.getvalue()


def docx_bytes():
    document = Document()
    document.add_heading("Account security", level=1)
    document.add_paragraph("Enable multi-factor authentication for every administrator.")
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_extract_pdf_preserves_page_number():
    pages = extract_document("guide.pdf", pdf_bytes())
    assert pages[0].page_number == 1
    assert "SSO" in pages[0].text


def test_extract_docx_preserves_heading_context():
    pages = extract_document("guide.docx", docx_bytes())
    assert pages[0].section == "Account security"
    assert "multi-factor" in pages[1].text


def test_rejects_unsupported_and_empty_files():
    with pytest.raises(ValueError, match="Unsupported"):
        extract_document("guide.txt", b"hello")
    with pytest.raises(ValueError, match="empty"):
        extract_document("guide.pdf", b"")


def test_chunking_has_overlap_and_source_metadata():
    pages = [ExtractedPage(" ".join(f"word{i}" for i in range(230)), 3, "Billing")]
    chunks = chunk_pages(pages, chunk_size=100, overlap=20)
    assert len(chunks) == 3
    assert chunks[0].content.split()[-20:] == chunks[1].content.split()[:20]
    assert chunks[0].page_number == 3 and chunks[0].section == "Billing"


def test_hybrid_retrieval_fuses_sparse_and_dense_rankings():
    rows = [{"content": "SSO setup for administrators", "embedding": [1.0, 0.0]},
            {"content": "Billing invoice payment guide", "embedding": [0.0, 1.0]}]
    hits = hybrid_search("SSO configuration", rows, FakeEmbedder())
    assert hits[0]["content"].startswith("SSO")
    assert hits[0]["sparse_rank"] == 1 and hits[0]["dense_rank"] == 1


def test_pipeline_is_tenant_scoped_and_deduplicates():
    pipeline = KnowledgePipeline(FakeEmbedder())
    payload = pdf_bytes()
    first = pipeline.ingest("tenant-a", "sso.pdf", payload)
    duplicate = pipeline.ingest("tenant-a", "same-content.pdf", payload)
    assert first["chunk_count"] >= 1 and duplicate["duplicate"] is True
    assert pipeline.search("tenant-a", "SSO")
    assert pipeline.search("tenant-b", "SSO") == []
    assert pipeline.list_documents("tenant-b") == []
