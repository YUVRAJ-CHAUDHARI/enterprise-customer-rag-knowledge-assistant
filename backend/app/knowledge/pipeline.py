from __future__ import annotations

import hashlib
import uuid
from dataclasses import asdict
from threading import RLock

from .chunking import chunk_pages
from .documents import extract_document
from .embeddings import EmbeddingConfigurationError, OpenAIEmbeddingProvider
from .retrieval import hybrid_search


class KnowledgePipeline:
    """Tenant-scoped in-memory demo pipeline. Swap the store for PostgreSQL in persistence phase."""

    def __init__(self, embedder=None):
        self.embedder = embedder or OpenAIEmbeddingProvider()
        self._documents: dict[str, dict] = {}
        self._chunks: dict[str, list[dict]] = {}
        self._lock = RLock()

    def ingest(self, tenant_id: str, filename: str, content: bytes) -> dict:
        pages = extract_document(filename, content)
        chunks = chunk_pages(pages)
        checksum = hashlib.sha256(content).hexdigest()
        with self._lock:
            existing = next((doc for doc in self._documents.values()
                             if doc["tenant_id"] == tenant_id and doc["checksum"] == checksum), None)
            if existing:
                return {**existing, "duplicate": True}
        vectors = None
        embedding_status = "disabled"
        try:
            vectors = self.embedder.embed([chunk.content for chunk in chunks])
            embedding_status = "ready"
        except EmbeddingConfigurationError:
            pass
        except Exception as exc:
            raise RuntimeError("Embedding generation failed; document was not indexed") from exc
        document_id = str(uuid.uuid4())
        records = []
        for index, chunk in enumerate(chunks):
            records.append({"chunk_id": f"{document_id}:{index}", "document_id": document_id,
                            "tenant_id": tenant_id, "filename": filename,
                            "content": chunk.content, "page_number": chunk.page_number,
                            "section": chunk.section, "token_count": chunk.token_count,
                            "embedding": vectors[index] if vectors else None})
        document = {"document_id": document_id, "tenant_id": tenant_id, "filename": filename,
                    "checksum": checksum, "chunk_count": len(records),
                    "page_count": len(pages), "embedding_status": embedding_status,
                    "duplicate": False}
        with self._lock:
            self._documents[document_id] = document
            self._chunks[document_id] = records
        return document

    def search(self, tenant_id: str, query: str, limit: int = 5) -> list[dict]:
        with self._lock:
            records = [chunk.copy() for chunks in self._chunks.values() for chunk in chunks
                       if chunk["tenant_id"] == tenant_id]
        embedder = self.embedder if records and all(r.get("embedding") for r in records) else None
        return hybrid_search(query, records, embedder=embedder, limit=limit)

    def list_documents(self, tenant_id: str) -> list[dict]:
        with self._lock:
            return [{k: v for k, v in doc.items() if k != "tenant_id"}
                    for doc in self._documents.values() if doc["tenant_id"] == tenant_id]


knowledge_pipeline = KnowledgePipeline()
