from __future__ import annotations

import logging
import os
import time

from sqlalchemy import text

from ..database import engine, tenant_transaction
from .chunking import chunk_pages
from .documents import extract_document
from .embeddings import EmbeddingConfigurationError, OpenAIEmbeddingProvider
from .object_storage import ObjectStorage
from .pipeline import KnowledgePipeline
from .scanning import scan_bytes

log = logging.getLogger(__name__)


def process_one() -> bool:
    if engine is None:
        raise RuntimeError("DATABASE_URL is required for the durable ingestion worker")
    with engine.begin() as connection:
        job = connection.execute(text("SELECT * FROM app.claim_ingestion_job()")).mappings().first()
    if not job:
        return False
    tenant_id, job_id = str(job["tenant_id"]), str(job["job_id"])
    try:
        content = ObjectStorage().get(job["storage_uri"])
        scan_bytes(content)
        filename = job["storage_uri"].rsplit("/", 1)[-1]
        pages = extract_document(filename, content)
        chunks = chunk_pages(pages)
        embedder = OpenAIEmbeddingProvider()
        try:
            vectors = embedder.embed([chunk.content for chunk in chunks])
        except EmbeddingConfigurationError:
            vectors = None
        with tenant_transaction(tenant_id) as connection:
            for index, chunk in enumerate(chunks):
                vector = vectors[index] if vectors else None
                connection.execute(text("""
                    INSERT INTO document_chunks
                      (tenant_id, document_version_id, chunk_index, content, token_count,
                       page_number, section_path, metadata, embedding)
                    VALUES (:tenant_id, :version_id, :idx, :content, :tokens, :page,
                            :section, CAST(:metadata AS jsonb), CAST(:embedding AS vector))
                    ON CONFLICT (tenant_id, document_version_id, chunk_index) DO UPDATE
                      SET content = EXCLUDED.content, embedding = EXCLUDED.embedding
                """), {"tenant_id": tenant_id, "version_id": job["version_id"],
                       "idx": index, "content": chunk.content, "tokens": chunk.token_count,
                       "page": chunk.page_number, "section": chunk.section,
                       "metadata": "{}", "embedding": "[" + ",".join(map(str, vector)) + "]" if vector else None})
            connection.execute(text("""
                UPDATE document_versions SET extraction_status = 'ready'
                WHERE tenant_id = :tenant_id AND id = :version_id
            """), {"tenant_id": tenant_id, "version_id": job["version_id"]})
            connection.execute(text("""
                UPDATE ingestion_jobs SET status = 'succeeded', finished_at = now()
                WHERE tenant_id = :tenant_id AND id = :job_id
            """), {"tenant_id": tenant_id, "job_id": job_id})
    except Exception as exc:
        log.exception("Ingestion job %s failed", job_id)
        with tenant_transaction(tenant_id) as connection:
            connection.execute(text("""
                UPDATE document_versions SET extraction_status = 'failed'
                WHERE tenant_id = :tenant_id AND id = :version_id
            """), {"tenant_id": tenant_id, "version_id": job["version_id"]})
            connection.execute(text("""
                UPDATE ingestion_jobs SET status = 'failed', error_code = 'INGESTION_FAILED',
                  error_summary = :message, finished_at = now()
                WHERE tenant_id = :tenant_id AND id = :job_id
            """), {"tenant_id": tenant_id, "job_id": job_id, "message": str(exc)[:500]})
    return True


def run_worker() -> None:
    interval = float(os.getenv("WORKER_POLL_SECONDS", "3"))
    while True:
        if not process_one():
            time.sleep(interval)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_worker()
