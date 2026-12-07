from __future__ import annotations

import json
import math
from pathlib import Path


def evaluate_retrieval(dataset_path: str, search_fn, k: int = 5) -> dict:
    """Compute Recall@k, MRR@k and nDCG@k from query/expected_document_ids cases."""
    if k < 1:
        raise ValueError("k must be at least 1")
    cases = json.loads(Path(dataset_path).read_text(encoding="utf-8"))
    recalls, reciprocal_ranks, ndcgs = [], [], []
    for case in cases:
        expected = set(case["expected_document_ids"])
        hits = search_fn(case["query"], k)
        ranked = [
            str(hit.get("document_id") or hit.get("id"))
            for hit in hits
            if hit.get("document_id") is not None or hit.get("id") is not None
        ]
        relevant = [1 if doc_id in expected else 0 for doc_id in ranked]
        recalls.append(len(set(ranked) & expected) / max(len(expected), 1))
        first = next((i for i, value in enumerate(relevant, 1) if value), None)
        reciprocal_ranks.append(1 / first if first else 0.0)
        dcg = sum(value / math.log2(index + 2) for index, value in enumerate(relevant))
        ideal = sum(1 / math.log2(index + 2) for index in range(min(len(expected), k)))
        ndcgs.append(dcg / ideal if ideal else 0.0)
    count = max(len(cases), 1)
    return {
        "cases": len(cases),
        "k": k,
        "recall_at_k": sum(recalls) / count,
        "mrr_at_k": sum(reciprocal_ranks) / count,
        "ndcg_at_k": sum(ndcgs) / count,
    }


if __name__ == "__main__":
    raise SystemExit(
        "Import evaluate_retrieval(dataset_path, search_fn) from an authenticated evaluation runner."
    )
