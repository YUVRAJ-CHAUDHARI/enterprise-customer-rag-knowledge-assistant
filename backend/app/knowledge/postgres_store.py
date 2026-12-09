from __future__ import annotations

import json
import uuid
from .object_storage import ObjectStorage

from sqlalchemy import text
from sqlalchemy.engine import Engine

from ..database import tenant_transaction


class PostgresKnowledgeStore:
    """Durable tenant-scoped document/version/chunk store backed by PostgreSQL + pgvector."""

    def __init__(self, engine: Engine):
        self.engine = engine

    def ingest(self, tenant_id: str, filename: str, checksum: str, pages: list,
               chunks: list, vectors: list[list[float]] | None, storage_uri: str | None = None) -> dict:
        document_id = None
        with tenant_transaction(tenant_id, self.engine) as connection:
            duplicate = connection.execute(text("""
                SELECT d.id, d.title, v.id AS version_id, v.version_number,
                       (SELECT count(*) FROM document_chunks c
                        WHERE c.tenant_id = d.tenant_id
                          AND c.document_version_id = v.id) AS chunk_count
                FROM documents d
                JOIN document_versions v
                  ON v.tenant_id = d.tenant_id AND v.document_id = d.id
                WHERE d.tenant_id = :tenant_id
                  AND v.checksum_sha256 = :checksum
                  AND d.lifecycle_status = 'active'
                LIMIT 1
            """), {"tenant_id": tenant_id, "checksum": checksum}).mappings().first()
            if duplicate:
                return {
                    "document_id": str(duplicate["id"]),
                    "filename": duplicate["title"],
                    "version": duplicate["version_number"],
                    "chunk_count": duplicate["chunk_count"],
                    "page_count": len(pages),
                    "embedding_status": "ready" if vectors else "disabled",
                    "duplicate": True,
                    "storage": "postgresql",
                }

            existing = connection.execute(text("""
                SELECT id FROM documents
                WHERE tenant_id = :tenant_id AND title = :title
                  AND lifecycle_status <> 'deleted'
                ORDER BY created_at LIMIT 1
            """), {"tenant_id": tenant_id, "title": filename}).scalar_one_or_none()
            if existing:
                document_id = existing
                version_number = connection.execute(text("""
                    SELECT COALESCE(MAX(version_number), 0) + 1
                    FROM document_versions
                    WHERE tenant_id = :tenant_id AND document_id = :document_id
                """), {"tenant_id": tenant_id, "document_id": document_id}).scalar_one()
            else:
                document_id = connection.execute(text("""
                    INSERT INTO documents (tenant_id, source_type, title, lifecycle_status)
                    VALUES (:tenant_id, 'upload', :title, 'active')
                    RETURNING id
                """), {"tenant_id": tenant_id, "title": filename}).scalar_one()
                version_number = 1

            version_id = connection.execute(text("""
                INSERT INTO document_versions
                    (tenant_id, document_id, version_number, checksum_sha256,
                     mime_type, storage_uri, extraction_status,
                     chunking_profile, parser_version)
                VALUES (:tenant_id, :document_id, :version_number, :checksum,
                        :mime_type, :storage_uri, 'ready', 'word-900-overlap-150-v1',
                        'pypdf-docx-v1')
                RETURNING id
            """), {
                "tenant_id": tenant_id,
                "document_id": document_id,
                "version_number": version_number,
                "checksum": checksum,
                "mime_type": "application/pdf" if filename.lower().endswith(".pdf")
                             else "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "storage_uri": storage_uri or f"inline://sha256/{checksum}",
            }).scalar_one()
            connection.execute(text("""
                UPDATE documents SET current_version_id = :version_id, updated_at = now()
                WHERE tenant_id = :tenant_id AND id = :document_id
            """), {"version_id": version_id, "tenant_id": tenant_id, "document_id": document_id})

            for role in ("tenant_admin", "support_agent"):
                connection.execute(text("""
                    INSERT INTO document_role_grants (tenant_id, document_id, role_code, permission)
                    VALUES (:tenant_id, :document_id, :role_code, 'read')
                    ON CONFLICT (tenant_id, document_id, role_code)
                    DO UPDATE SET permission = 'read'
                """), {"tenant_id": tenant_id, "document_id": document_id, "role_code": role})

            for index, chunk in enumerate(chunks):
                vector = vectors[index] if vectors else None
                connection.execute(text("""
                    INSERT INTO document_chunks
                        (tenant_id, document_version_id, chunk_index, content,
                         token_count, page_number, section_path, metadata, embedding)
                    VALUES
                        (:tenant_id, :version_id, :chunk_index, :content,
                         :token_count, :page_number, :section_path,
                         CAST(:metadata AS jsonb), CAST(:embedding AS vector))
                """), {
                    "tenant_id": tenant_id,
                    "version_id": version_id,
                    "chunk_index": index,
                    "content": chunk.content,
                    "token_count": chunk.token_count,
                    "page_number": chunk.page_number,
                    "section_path": chunk.section,
                    "metadata": json.dumps({"filename": filename, "page_number": chunk.page_number,
                                            "section": chunk.section}),
                    "embedding": "[" + ",".join(str(value) for value in vector) + "]" if vector else None,
                })

            connection.execute(text("""
                INSERT INTO ingestion_jobs
                    (tenant_id, document_id, document_version_id, job_type, status,
                     attempt_count, started_at, finished_at)
                VALUES (:tenant_id, :document_id, :version_id, 'ingest', 'succeeded',
                        1, now(), now())
            """), {"tenant_id": tenant_id, "document_id": document_id, "version_id": version_id})

        return {
            "document_id": str(document_id),
            "filename": filename,
            "version": version_number,
            "chunk_count": len(chunks),
            "page_count": len(pages),
            "embedding_status": "ready" if vectors else "disabled",
            "duplicate": False,
            "storage": "postgresql",
        }

    def search(self, tenant_id: str, role_code: str, query: str,
               query_vector: list[float] | None, limit: int = 5,
               retrieval_mode: str = "hybrid") -> list[dict]:
        if retrieval_mode not in {"sparse", "dense", "hybrid"}:
            raise ValueError("retrieval_mode must be sparse, dense or hybrid")
        vector_literal = ("[" + ",".join(str(value) for value in query_vector) + "]"
                          if query_vector else None)
        with tenant_transaction(tenant_id, self.engine) as connection:
            rows = connection.execute(text("""
                WITH visible AS (
                    SELECT c.id, c.content, c.page_number, c.section_path,
                           c.chunk_index, c.embedding, d.id AS document_id,
                           d.title AS filename, v.version_number
                    FROM document_chunks c
                    JOIN document_versions v
                      ON v.tenant_id = c.tenant_id AND v.id = c.document_version_id
                    JOIN documents d
                      ON d.tenant_id = v.tenant_id AND d.id = v.document_id
                    JOIN document_role_grants g
                      ON g.tenant_id = d.tenant_id AND g.document_id = d.id
                    WHERE c.tenant_id = :tenant_id
                      AND d.lifecycle_status = 'active'
                      AND d.current_version_id = v.id
                      AND v.extraction_status = 'ready'
                      AND g.role_code = :role_code
                      AND g.permission IN ('read', 'manage')
                ),
                sparse AS (
                    SELECT id, row_number() OVER
                        (ORDER BY ts_rank_cd(to_tsvector('english', content),
                                             websearch_to_tsquery('english', :query)) DESC) AS rank
                    FROM visible
                    WHERE :use_sparse
                      AND to_tsvector('english', content) @@ websearch_to_tsquery('english', :query)
                ),
                dense AS (
                    SELECT id, row_number() OVER
                        (ORDER BY embedding <=> CAST(:query_vector AS vector)) AS rank
                    FROM visible
                    WHERE :use_dense AND embedding IS NOT NULL
                ),
                fused AS (
                    SELECT COALESCE(s.id, d.id) AS id,
                           s.rank AS sparse_rank, d.rank AS dense_rank,
                           COALESCE(1.0 / (:rrf_k + s.rank), 0) +
                           COALESCE(1.0 / (:rrf_k + d.rank), 0) AS score
                    FROM sparse s FULL OUTER JOIN dense d ON d.id = s.id
                )
                SELECT v.id AS chunk_id, v.document_id, v.filename, v.version_number,
                       v.content, v.page_number, v.section_path AS section,
                       f.score, f.sparse_rank, f.dense_rank
                FROM fused f JOIN visible v ON v.id = f.id
                ORDER BY f.score DESC
                LIMIT :limit
            """), {
                "tenant_id": tenant_id,
                "role_code": role_code,
                "query": query,
                "query_vector": vector_literal,
                "use_sparse": retrieval_mode in {"sparse", "hybrid"},
                "use_dense": retrieval_mode in {"dense", "hybrid"} and query_vector is not None,
                "rrf_k": 60,
                "limit": limit,
            }).mappings().all()
        return [dict(row) for row in rows]

    def list_documents(self, tenant_id: str, role_code: str) -> list[dict]:
        with tenant_transaction(tenant_id, self.engine) as connection:
            rows = connection.execute(text("""
                SELECT d.id AS document_id, d.title AS filename, d.lifecycle_status,
                       v.version_number, v.extraction_status,
                       (SELECT count(*) FROM document_chunks c
                        WHERE c.tenant_id = d.tenant_id
                          AND c.document_version_id = v.id) AS chunk_count
                FROM documents d
                JOIN document_versions v
                  ON v.tenant_id = d.tenant_id AND v.id = d.current_version_id
                JOIN document_role_grants g
                  ON g.tenant_id = d.tenant_id AND g.document_id = d.id
                WHERE d.tenant_id = :tenant_id AND d.lifecycle_status = 'active'
                      AND d.current_version_id = v.id
                      AND v.extraction_status = 'ready'
                      AND g.role_code = :role_code AND g.permission IN ('read', 'manage')
                ORDER BY d.updated_at DESC
            """), {"tenant_id": tenant_id, "role_code": role_code}).mappings().all()
        return [dict(row) for row in rows]

    def delete_document(self, tenant_id: str, document_id: str) -> bool:
        with tenant_transaction(tenant_id, self.engine) as connection:
            result = connection.execute(text("""
                UPDATE documents SET lifecycle_status = 'deleted', purge_after = now() + interval '30 days', updated_at = now()
                WHERE tenant_id = :tenant_id AND id = :document_id
                  AND lifecycle_status = 'active'
            """), {"tenant_id": tenant_id, "document_id": document_id})
            if result.rowcount:
                connection.execute(text("""
                    UPDATE document_versions SET extraction_status = 'deleted'
                    WHERE tenant_id = :tenant_id AND document_id = :document_id
                """), {"tenant_id": tenant_id, "document_id": document_id})
                connection.execute(text("""
                    INSERT INTO ingestion_jobs
                        (tenant_id, document_id, job_type, status, attempt_count, started_at, finished_at)
                    VALUES (:tenant_id, :document_id, 'delete', 'succeeded', 1, now(), now())
                """), {"tenant_id": tenant_id, "document_id": document_id})
                return True
        return False
