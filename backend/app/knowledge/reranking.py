from __future__ import annotations

import os


class CrossEncoderReranker:
    """Optional local cross-encoder reranker; gracefully disabled unless configured."""

    def __init__(self, model_name: str | None = None):
        self.model_name = model_name or os.getenv("RERANKER_MODEL")
        self._model = None

    def rerank(self, query: str, hits: list[dict], limit: int) -> list[dict]:
        if not self.model_name or not hits:
            return hits[:limit]
        if self._model is None:
            try:
                from sentence_transformers import CrossEncoder
            except ImportError as exc:
                raise RuntimeError("Install the 'rerank' extra to use RERANKER_MODEL") from exc
            self._model = CrossEncoder(self.model_name)
        pairs = [(query, hit["content"]) for hit in hits]
        scores = self._model.predict(pairs)
        ranked = [{**hit, "rerank_score": float(score)}
                  for hit, score in zip(hits, scores)]
        return sorted(ranked, key=lambda item: item["rerank_score"], reverse=True)[:limit]
