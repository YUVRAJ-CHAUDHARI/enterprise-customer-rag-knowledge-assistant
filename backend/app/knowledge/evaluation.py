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
        # Retrieval returns chunks, but relevance labels are document-level.
        # Count only the first occurrence of each document in its ranked order.
        ranked = list(dict.fromkeys(
            str(hit.get("document_id") or hit.get("id"))
            for hit in hits
            if hit.get("document_id") is not None or hit.get("id") is not None
        ))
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

_CLAIM_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "based", "be", "by", "can", "could",
    "for", "from", "in", "is", "it", "may", "of", "on", "or", "our", "please",
    "should", "support", "supported", "the", "their", "this", "to", "use", "we",
    "with", "you", "your", "approved", "documentation", "document", "content",
    "section", "answer", "following", "below",
}


def evaluate_claim_support(
    answer: str,
    cited_evidence: list[str],
    min_token_coverage: float = 0.2,
) -> dict:
    """Measure conservative lexical coverage of answer claims by cited evidence.

    This is a deterministic screening heuristic, not semantic NLI or proof of entailment.
    It intentionally fails closed when a substantive claim has too little lexical overlap.
    """
    import re

    if not 0.0 <= min_token_coverage <= 1.0:
        raise ValueError("min_token_coverage must be between 0 and 1")
    evidence_tokens = {
        token
        for evidence in cited_evidence
        for token in re.findall(r"[a-z0-9]+", evidence.lower())
        if token not in _CLAIM_STOPWORDS and len(token) > 1
    }
    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", answer.strip())
        if sentence.strip()
    ]
    claims = []
    for sentence in sentences:
        tokens = {
            token for token in re.findall(r"[a-z0-9]+", sentence.lower())
            if token not in _CLAIM_STOPWORDS and len(token) > 1
        }
        if not tokens:
            continue
        overlap = sorted(tokens & evidence_tokens)
        coverage = len(overlap) / len(tokens)
        claims.append({
            "claim": sentence,
            "token_coverage": round(coverage, 4),
            "matched_terms": overlap,
            "supported": coverage >= min_token_coverage,
        })
    supported = sum(1 for claim in claims if claim["supported"])
    return {
        "claim_count": len(claims),
        "supported_claim_count": supported,
        "claim_coverage": round(supported / len(claims), 4) if claims else 0.0,
        "all_claims_supported": bool(claims) and supported == len(claims),
        "method": "lexical_overlap_heuristic",
        "claims": claims,
    }
