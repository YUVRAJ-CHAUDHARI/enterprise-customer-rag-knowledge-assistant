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



class FakeStore:
    def __init__(self):
        self.calls = []

    def search(self, tenant_id, role_code, query, query_vector, limit, retrieval_mode="hybrid"):
        self.calls.append({
            "tenant_id": tenant_id, "role_code": role_code, "query": query,
            "query_vector": query_vector, "limit": limit, "retrieval_mode": retrieval_mode,
        })
        return [{"document_id": "doc-a", "content": "first"},
                {"document_id": "doc-b", "content": "second"}]


class FakeReranker:
    model_name = "test-cross-encoder"

    def rerank(self, query, hits, limit):
        return [{**hit, "rerank_score": float(len(hits) - index)}
                for index, hit in enumerate(reversed(hits))][:limit]


def test_postgres_pipeline_can_measure_sparse_dense_and_hybrid_modes():
    store = FakeStore()
    pipeline = KnowledgePipeline(FakeEmbedder(), store=store, reranker=FakeReranker())

    sparse = pipeline.search("tenant-a", "SSO", retrieval_mode="sparse", apply_reranker=False)
    dense = pipeline.search("tenant-a", "SSO", retrieval_mode="dense", apply_reranker=False,
                            require_dense=True)
    hybrid = pipeline.search("tenant-a", "SSO", retrieval_mode="hybrid", apply_reranker=True)

    assert [call["retrieval_mode"] for call in store.calls] == ["sparse", "dense", "hybrid"]
    assert store.calls[0]["query_vector"] is None
    assert store.calls[1]["query_vector"] == [1.0, 0.0]
    assert sparse[0]["document_id"] == "doc-a"
    assert dense[0]["document_id"] == "doc-a"
    assert hybrid[0]["document_id"] == "doc-b"
    assert hybrid[0]["rerank_score"] == 2.0


def test_dense_evaluation_fails_closed_without_configured_embeddings():
    from app.knowledge.embeddings import EmbeddingConfigurationError

    class MissingEmbedder:
        def embed(self, texts):
            raise EmbeddingConfigurationError("missing key")

    pipeline = KnowledgePipeline(MissingEmbedder(), store=FakeStore(), reranker=FakeReranker())
    with pytest.raises(RuntimeError, match="requires configured embeddings"):
        pipeline.search("tenant-a", "SSO", retrieval_mode="dense", require_dense=True)


def test_reranker_evaluation_requires_an_explicit_model():
    pipeline = KnowledgePipeline(FakeEmbedder(), store=FakeStore())
    with pytest.raises(RuntimeError, match="RERANKER_MODEL"):
        pipeline.search("tenant-a", "SSO", retrieval_mode="sparse", require_reranker=True)



def test_cross_encoder_reranker_uses_configured_model_scores(monkeypatch):
    import sys
    from types import SimpleNamespace
    from app.knowledge.reranking import CrossEncoderReranker

    class FakeCrossEncoder:
        def __init__(self, model_name):
            assert model_name == "test-reranker"

        def predict(self, pairs):
            assert len(pairs) == 2
            return [0.1, 0.9]

    monkeypatch.setitem(sys.modules, "sentence_transformers",
                        SimpleNamespace(CrossEncoder=FakeCrossEncoder))
    reranker = CrossEncoderReranker("test-reranker")
    hits = [
        {"content": "low score", "document_id": "doc-a"},
        {"content": "high score", "document_id": "doc-b"},
    ]
    ranked = reranker.rerank("query", hits, limit=2)
    assert ranked[0]["document_id"] == "doc-b"
    assert ranked[0]["rerank_score"] == 0.9



def test_local_embedding_provider_pads_and_caches_vectors(monkeypatch):
    import sys
    from types import SimpleNamespace
    from app.knowledge.embeddings import LocalSentenceTransformerEmbeddingProvider

    class FakeSentenceTransformer:
        def __init__(self, model_name):
            assert model_name == "test-local-model"
            self.calls = []

        def encode(self, texts, convert_to_numpy, normalize_embeddings):
            assert convert_to_numpy is True and normalize_embeddings is True
            self.calls.append(list(texts))
            return [[0.6, 0.8] for _ in texts]

    monkeypatch.setitem(sys.modules, "sentence_transformers",
                        SimpleNamespace(SentenceTransformer=FakeSentenceTransformer))
    provider = LocalSentenceTransformerEmbeddingProvider("test-local-model")
    first = provider.embed(["SSO query", "SSO query"])
    second = provider.embed(["SSO query"])
    assert len(first[0]) == 1536
    assert first[0][:2] == [0.6, 0.8]
    assert all(value == 0.0 for value in first[0][2:])
    assert first[0] == first[1] == second[0]
    assert provider._model.calls == [["SSO query"]]


def test_local_embedding_provider_rejects_oversized_vectors(monkeypatch):
    import sys
    from types import SimpleNamespace
    from app.knowledge.embeddings import LocalSentenceTransformerEmbeddingProvider

    class FakeSentenceTransformer:
        def __init__(self, _model_name):
            pass

        def encode(self, texts, **_kwargs):
            return [[0.1] * 1537 for _ in texts]

    monkeypatch.setitem(sys.modules, "sentence_transformers",
                        SimpleNamespace(SentenceTransformer=FakeSentenceTransformer))
    provider = LocalSentenceTransformerEmbeddingProvider("test-local-model")
    with pytest.raises(ValueError, match="exceeds the pgvector schema"):
        provider.embed(["too-large"])
