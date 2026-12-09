from __future__ import annotations

import math
import re
from collections import Counter
from typing import Protocol


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


def _terms(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right))
    norm_l = math.sqrt(sum(a * a for a in left))
    norm_r = math.sqrt(sum(b * b for b in right))
    return dot / (norm_l * norm_r) if norm_l and norm_r else 0.0


def hybrid_search(query: str, records: list[dict], embedder: Embedder | None = None,
                  limit: int = 5, rrf_k: int = 60) -> list[dict]:
    """Fuse BM25-like sparse ranking and cosine dense ranking with reciprocal rank fusion."""
    if not query.strip() or limit < 1:
        return []
    query_terms = _terms(query)
    if not query_terms or not records:
        return []
    docs = [_terms(record["content"]) for record in records]
    doc_freq = Counter(term for term in set(query_terms)
                       for doc in docs if term in set(doc))
    avg_len = sum(map(len, docs)) / max(len(docs), 1)
    sparse_scores: list[tuple[int, float]] = []
    for idx, tokens in enumerate(docs):
        counts = Counter(tokens)
        score = 0.0
        for term in set(query_terms):
            frequency = counts[term]
            if not frequency:
                continue
            idf = math.log(1 + (len(docs) - doc_freq[term] + 0.5) / (doc_freq[term] + 0.5))
            denominator = frequency + 1.5 * (1 - 0.75 + 0.75 * len(tokens) / max(avg_len, 1))
            score += idf * frequency * 2.5 / denominator
        if score > 0:
            sparse_scores.append((idx, score))
    sparse_scores.sort(key=lambda item: item[1], reverse=True)
    dense_scores: list[tuple[int, float]] = []
    if embedder is not None and all(record.get("embedding") for record in records):
        query_vector = embedder.embed([query])[0]
        dense_scores = [(idx, _cosine(query_vector, record["embedding"]))
                        for idx, record in enumerate(records)]
        dense_scores.sort(key=lambda item: item[1], reverse=True)
    fused: dict[int, float] = {}
    sparse_rank = {idx: rank for rank, (idx, _) in enumerate(sparse_scores, 1)}
    dense_rank = {idx: rank for rank, (idx, _) in enumerate(dense_scores, 1)}
    for idx in set(sparse_rank) | set(dense_rank):
        fused[idx] = (1 / (rrf_k + sparse_rank[idx]) if idx in sparse_rank else 0.0) + \
                     (1 / (rrf_k + dense_rank[idx]) if idx in dense_rank else 0.0)
    ordered = sorted(fused, key=fused.get, reverse=True)[:limit]
    return [{**records[idx], "score": round(fused[idx], 6),
             "sparse_rank": sparse_rank.get(idx), "dense_rank": dense_rank.get(idx)}
            for idx in ordered]
