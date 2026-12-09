import os
from io import BytesIO

import pytest
from docx import Document
from reportlab.pdfgen import canvas
from sqlalchemy import create_engine, text

from app.knowledge.pipeline import KnowledgePipeline
from app.knowledge.postgres_store import PostgresKnowledgeStore

ADMIN_URL = os.getenv("DATABASE_ADMIN_URL")
RUNTIME_URL = os.getenv("DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not ADMIN_URL or not RUNTIME_URL,
    reason="Set DATABASE_ADMIN_URL and DATABASE_URL for PostgreSQL persistence tests",
)
TENANT_A = "10000000-0000-4000-8000-000000000001"
TENANT_B = "10000000-0000-4000-8000-000000000002"


class FakeEmbedder:
    def embed(self, texts):
        vector = [0.0] * 1536
        vector[0] = 1.0
        return [vector for _ in texts]


def make_pdf(text_value):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, text_value)
    pdf.save()
    return buffer.getvalue()


@pytest.fixture
def pipeline():
    admin = create_engine(ADMIN_URL)
    with admin.begin() as connection:
        connection.execute(text("DELETE FROM ingestion_jobs WHERE tenant_id IN (:a, :b)"),
                           {"a": TENANT_A, "b": TENANT_B})
        connection.execute(text("DELETE FROM documents WHERE tenant_id IN (:a, :b)"),
                           {"a": TENANT_A, "b": TENANT_B})
    runtime = create_engine(RUNTIME_URL, pool_pre_ping=True)
    instance = KnowledgePipeline(embedder=FakeEmbedder(),
                                 store=PostgresKnowledgeStore(runtime))
    yield instance
    with admin.begin() as connection:
        connection.execute(text("DELETE FROM ingestion_jobs WHERE tenant_id IN (:a, :b)"),
                           {"a": TENANT_A, "b": TENANT_B})
        connection.execute(text("DELETE FROM documents WHERE tenant_id IN (:a, :b)"),
                           {"a": TENANT_A, "b": TENANT_B})
    runtime.dispose()
    admin.dispose()


def test_persists_chunks_and_returns_hybrid_search_results(pipeline):
    result = pipeline.ingest(TENANT_A, "sso-guide.pdf",
                             make_pdf("Configure SSO in the security settings"))
    assert result["storage"] == "postgresql"
    assert result["embedding_status"] == "ready"
    assert result["chunk_count"] >= 1

    sparse = pipeline.search(TENANT_A, "SSO security", role_code="support_agent",
                             retrieval_mode="sparse", apply_reranker=False)
    dense = pipeline.search(TENANT_A, "SSO security", role_code="support_agent",
                            retrieval_mode="dense", apply_reranker=False, require_dense=True)
    hybrid = pipeline.search(TENANT_A, "SSO security", role_code="support_agent",
                             retrieval_mode="hybrid", apply_reranker=False, require_dense=True)
    assert sparse and dense and hybrid
    assert sparse[0]["filename"] == "sso-guide.pdf"
    assert sparse[0]["sparse_rank"] is not None and sparse[0]["dense_rank"] is None
    assert dense[0]["dense_rank"] is not None and dense[0]["sparse_rank"] is None
    assert hybrid[0]["dense_rank"] is not None and hybrid[0]["sparse_rank"] is not None


def test_duplicate_content_is_idempotent_and_new_content_versions(pipeline):
    first_bytes = make_pdf("Configure SSO from the admin settings")
    first = pipeline.ingest(TENANT_A, "security-guide.pdf", first_bytes)
    duplicate = pipeline.ingest(TENANT_A, "renamed-copy.pdf", first_bytes)
    changed = pipeline.ingest(TENANT_A, "security-guide.pdf",
                              make_pdf("Rotate the signing certificate every year"))

    assert duplicate["duplicate"] is True
    assert duplicate["document_id"] == first["document_id"]
    assert changed["document_id"] == first["document_id"]
    assert changed["version"] == 2


def test_tenant_isolation_and_soft_delete(pipeline):
    private = pipeline.ingest(TENANT_A, "northstar-private.pdf",
                              make_pdf("Northstar confidential SSO runbook"))
    assert pipeline.search(TENANT_B, "Northstar confidential",
                           role_code="support_agent") == []
    assert pipeline.list_documents(TENANT_B, role_code="support_agent") == []

    assert pipeline.delete_document(TENANT_A, private["document_id"]) is True
    assert pipeline.search(TENANT_A, "Northstar confidential",
                           role_code="support_agent") == []
    assert pipeline.delete_document(TENANT_B, private["document_id"]) is False


def test_customer_role_cannot_retrieve_document_grants(pipeline):
    pipeline.ingest(TENANT_A, "agent-only.pdf", make_pdf("Agent-only escalation guide"))
    assert pipeline.search(TENANT_A, "escalation guide", role_code="customer") == []
