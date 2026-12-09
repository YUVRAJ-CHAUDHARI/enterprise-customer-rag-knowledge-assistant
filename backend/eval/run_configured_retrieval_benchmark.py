from __future__ import annotations

import json
import os
import tempfile
from io import BytesIO
from pathlib import Path

from docx import Document

from app.database import engine
from app.knowledge.embeddings import (\n    LocalSentenceTransformerEmbeddingProvider,\n    OpenAIEmbeddingProvider,\n)
from app.knowledge.evaluation import evaluate_retrieval
from app.knowledge.pipeline import KnowledgePipeline
from app.knowledge.postgres_store import PostgresKnowledgeStore
from app.knowledge.reranking import CrossEncoderReranker

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "eval" / "retrieval_corpus.json"
DATASET = ROOT / "eval" / "retrieval_golden.json"


def docx_bytes(title: str, content: str) -> bytes:
    document = Document()
    document.add_heading(title, level=1)
    document.add_paragraph(content)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def main() -> int:
    tenant_id = os.getenv("EVAL_TENANT_ID", "").strip()
    if engine is None:
        raise RuntimeError("DATABASE_URL must point to a migrated PostgreSQL + pgvector database")
    if not tenant_id:
        raise RuntimeError("EVAL_TENANT_ID must identify a dedicated synthetic evaluation tenant")

    provider = os.getenv("EMBEDDING_PROVIDER", "openai").strip().lower()
    if provider == "local":
        embedder = LocalSentenceTransformerEmbeddingProvider()
    elif provider == "openai":
        embedder = OpenAIEmbeddingProvider()
        if not embedder.api_key:
            raise RuntimeError("OPENAI_API_KEY is required; sparse fallback is not accepted in this benchmark")
    else:
        raise RuntimeError("EMBEDDING_PROVIDER must be 'local' or 'openai'")
    reranker = CrossEncoderReranker()
    if not reranker.model_name:
        raise RuntimeError("RERANKER_MODEL is required to validate reranking")
    pipeline = KnowledgePipeline(embedder=embedder,
                                 store=PostgresKnowledgeStore(engine),
                                 reranker=reranker)

    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    max_cases = int(os.getenv("EVAL_MAX_CASES", "0"))
    if max_cases > 0:
        dataset = dataset[:max_cases]
    document_ids = {}
    created_ids = []
    try:
        for record in corpus:
            filename = f"__rag_eval__{record['id']}.docx"
            ingested = pipeline.ingest(
                tenant_id, filename, docx_bytes(record["title"], record["content"])
            )
            document_ids[record["id"]] = ingested["document_id"]
            created_ids.append(ingested["document_id"])

        cases = []
        for case in dataset:
            expected = [document_ids[item] for item in case["expected_document_ids"]]
            cases.append({"query": case["query"], "expected_document_ids": expected})

        with tempfile.TemporaryDirectory(prefix="rag-eval-") as directory:
            dataset_path = Path(directory) / "retrieval-golden.json"
            dataset_path.write_text(json.dumps(cases), encoding="utf-8")
            results = {}
            for mode in ("sparse", "dense", "hybrid"):
                for apply_reranker in (False, True):
                    label = f"{mode}_{'reranked' if apply_reranker else 'raw'}"
                    metrics = evaluate_retrieval(
                        str(dataset_path),
                        lambda query, k, mode=mode, rerank=apply_reranker: pipeline.search(
                            tenant_id, query, limit=k, role_code="support_agent",
                            retrieval_mode=mode, apply_reranker=rerank,
                            require_dense=mode in {"dense", "hybrid"},
                            require_reranker=rerank,
                        ),
                        k=5,
                    )
                    results[label] = metrics

        output = {
            "benchmark": "configured_postgres_dense_hybrid_reranking_v1",
            "database": "PostgreSQL + pgvector",
            "embedding_provider": provider,
            "embedding_model": getattr(embedder, "model_name", getattr(embedder, "model", "unknown")),
            "reranker_model": reranker.model_name,
            "tenant_scope": "dedicated synthetic evaluation tenant",
            "corpus_documents": len(corpus),
            "queries": len(dataset),
            "results": results,
            "limitations": [
                "Results are specific to the configured embedding and reranker models.",
                "This synthetic corpus does not establish production customer-domain quality.",
                "Delete the dedicated evaluation tenant after reviewing the benchmark.",
            ],
        }
        print(json.dumps(output, indent=2))
        return 0
    finally:
        for document_id in set(created_ids):
            try:
                pipeline.delete_document(tenant_id, document_id)
            except Exception:
                # Preserve the original benchmark failure; cleanup can be retried by tenant admin.
                pass


if __name__ == "__main__":
    raise SystemExit(main())
