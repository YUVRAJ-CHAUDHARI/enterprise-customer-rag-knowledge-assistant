from __future__ import annotations

import hashlib
import uuid
from threading import RLock

from .chunking import chunk_pages
from .documents import extract_document
from .embeddings import EmbeddingConfigurationError, OpenAIEmbeddingProvider
from .reranking import CrossEncoderReranker
from .retrieval import hybrid_search


class KnowledgePipeline:
    """Tenant-scoped ingestion pipeline with PostgreSQL persistence when configured."""

    def __init__(self, embedder=None, store=None, reranker=None):
        self.embedder = embedder or OpenAIEmbeddingProvider()
        self.reranker = reranker or CrossEncoderReranker()
        if store is None:
            from ..database import engine
            if engine is not None:
                from .postgres_store import PostgresKnowledgeStore
                store = PostgresKnowledgeStore(engine)
        self.store = store
        self._documents: dict[str, dict] = {}
        self._chunks: dict[str, list[dict]] = {}
        self._lock = RLock()

    def ingest(self, tenant_id: str, filename: str, content: bytes) -> dict:
        pages = extract_document(filename, content)
        chunks = chunk_pages(pages)
        checksum = hashlib.sha256(content).hexdigest()
        vectors = None
        try:
            vectors = self.embedder.embed([chunk.content for chunk in chunks])
        except EmbeddingConfigurationError:
            pass
        except Exception as exc:
            raise RuntimeError("Embedding generation failed; document was not indexed") from exc

        if self.store is not None:
            return self.store.ingest(tenant_id, filename, checksum, pages, chunks, vectors)

        with self._lock:
            existing = next((doc for doc in self._documents.values()
                             if doc["tenant_id"] == tenant_id and doc["checksum"] == checksum), None)
            if existing:
                return {k: v for k, v in {**existing, "duplicate": True}.items()
                        if k != "tenant_id"}
        document_id = str(uuid.uuid4())
        records = []
        for index, chunk in enumerate(chunks):
            records.append({"chunk_id": f"{document_id}:{index}", "document_id": document_id,
                            "tenant_id": tenant_id, "filename": filename, "version_number": 1,
                            "content": chunk.content, "page_number": chunk.page_number,
                            "section": chunk.section, "token_count": chunk.token_count,
                            "embedding": vectors[index] if vectors else None})
        document = {"document_id": document_id, "tenant_id": tenant_id, "filename": filename,
                    "checksum": checksum, "chunk_count": len(records),
                    "page_count": len(pages), "embedding_status": "ready" if vectors else "disabled",
                    "duplicate": False, "storage": "in-memory-demo"}
        with self._lock:
            self._documents[document_id] = document
            self._chunks[document_id] = records
        return {k: v for k, v in document.items() if k != "tenant_id"}

    def search(self, tenant_id: str, query: str, limit: int = 5,
               role_code: str = "support_agent", retrieval_mode: str = "hybrid",
               apply_reranker: bool = True, require_dense: bool = False,
               require_reranker: bool = False) -> list[dict]:
        if retrieval_mode not in {"sparse", "dense", "hybrid"}:
            raise ValueError("retrieval_mode must be sparse, dense or hybrid")
        if self.store is not None:
            query_vector = None
            if retrieval_mode in {"dense", "hybrid"}:
                try:
                    query_vector = self.embedder.embed([query])[0]
                except EmbeddingConfigurationError as exc:
                    if require_dense:
                        raise RuntimeError("Dense retrieval requires configured embeddings") from exc
                    retrieval_mode = "sparse"
                except Exception as exc:
                    raise RuntimeError("Query embedding generation failed") from exc
            if require_reranker and not getattr(self.reranker, "model_name", None):
                raise RuntimeError("RERANKER_MODEL is required for reranker evaluation")
            candidates = self.store.search(
                tenant_id, role_code, query, query_vector, max(limit * 4, limit),
                retrieval_mode=retrieval_mode,
            )
            if apply_reranker:
                try:
                    return self.reranker.rerank(query, candidates, limit)
                except Exception as exc:
                    raise RuntimeError("Configured retrieval reranker failed") from exc
            return candidates[:limit]

        if retrieval_mode != "hybrid" or require_dense or require_reranker:
            raise RuntimeError("Isolated retrieval evaluation modes require PostgreSQL storage")
        # Demo knowledge has no customer-specific document grants. Until explicit
        # customer ACLs are provisioned, only support staff may retrieve it.
        if role_code not in {"tenant_admin", "support_agent"}:
            return []
        with self._lock:
            records = [chunk.copy() for chunks in self._chunks.values() for chunk in chunks
                       if chunk["tenant_id"] == tenant_id]
        embedder = self.embedder if records and all(r.get("embedding") for r in records) else None
        candidates = hybrid_search(query, records, embedder=embedder, limit=max(limit * 4, limit))
        return self.reranker.rerank(query, candidates, limit) if apply_reranker else candidates[:limit]

    def list_documents(self, tenant_id: str, role_code: str = "support_agent") -> list[dict]:
        if self.store is not None:
            return self.store.list_documents(tenant_id, role_code)
        with self._lock:
            return [{k: v for k, v in doc.items() if k != "tenant_id"}
                    for doc in self._documents.values() if doc["tenant_id"] == tenant_id]

    def delete_document(self, tenant_id: str, document_id: str) -> bool:
        if self.store is not None:
            return self.store.delete_document(tenant_id, document_id)
        with self._lock:
            document = self._documents.get(document_id)
            if not document or document["tenant_id"] != tenant_id:
                return False
            self._documents.pop(document_id, None)
            self._chunks.pop(document_id, None)
            return True


knowledge_pipeline = KnowledgePipeline()
