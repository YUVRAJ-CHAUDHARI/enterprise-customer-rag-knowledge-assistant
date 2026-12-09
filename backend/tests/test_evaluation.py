import json

from app.knowledge.evaluation import evaluate_retrieval


def test_retrieval_metrics_match_hand_calculated_fixture(tmp_path):
    dataset = [
        {"query": "sso", "expected_document_ids": ["doc-a", "doc-b"]},
        {"query": "billing", "expected_document_ids": ["doc-c"]},
    ]
    path = tmp_path / "golden.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")

    results = {
        "sso": [{"document_id": "doc-b"}, {"document_id": "doc-x"}],
        "billing": [{"document_id": "doc-c"}],
    }
    metrics = evaluate_retrieval(str(path), lambda query, k: results[query][:k], k=2)

    assert metrics["cases"] == 2
    assert metrics["k"] == 2
    assert metrics["recall_at_k"] == 0.75
    assert metrics["mrr_at_k"] == 1.0
    assert 0.0 < metrics["ndcg_at_k"] <= 1.0


def test_empty_dataset_returns_zero_metrics(tmp_path):
    path = tmp_path / "empty.json"
    path.write_text("[]", encoding="utf-8")
    metrics = evaluate_retrieval(str(path), lambda *_: [], k=5)
    assert metrics == {
        "cases": 0,
        "k": 5,
        "recall_at_k": 0.0,
        "mrr_at_k": 0.0,
        "ndcg_at_k": 0.0,
    }

from app.knowledge.evaluation import evaluate_claim_support


def test_claim_support_evaluation_accepts_lexically_supported_claims():
    result = evaluate_claim_support(
        "Open Admin settings. Enable SSO using the security page.",
        ["Open Admin settings and enable SSO using the security page."],
    )
    assert result["all_claims_supported"] is True
    assert result["claim_count"] == 2
    assert result["method"] == "lexical_overlap_heuristic"


def test_claim_support_evaluation_rejects_unsupported_claims():
    result = evaluate_claim_support(
        "Open Admin settings. The product launches next Tuesday.",
        ["Open Admin settings and enable SSO using the security page."],
    )
    assert result["all_claims_supported"] is False
    assert result["supported_claim_count"] == 1
    assert result["claim_coverage"] == 0.5


def test_claim_support_evaluation_rejects_empty_evidence():
    result = evaluate_claim_support("Enable SSO in Admin settings.", [])
    assert result["all_claims_supported"] is False
    assert result["claim_coverage"] == 0.0


def test_claim_support_threshold_must_be_valid():
    import pytest
    with pytest.raises(ValueError):
        evaluate_claim_support("Claim.", ["Claim."], min_token_coverage=1.1)



def test_retrieval_metrics_deduplicate_multiple_chunks_from_same_document(tmp_path):
    dataset = [{"query": "sso", "expected_document_ids": ["doc-a", "doc-b"]}]
    path = tmp_path / "golden-duplicates.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")
    hits = [
        {"document_id": "doc-a", "chunk_id": "chunk-1"},
        {"document_id": "doc-a", "chunk_id": "chunk-2"},
        {"document_id": "doc-b", "chunk_id": "chunk-3"},
    ]
    metrics = evaluate_retrieval(str(path), lambda _query, _k: hits, k=3)
    assert metrics["recall_at_k"] == 1.0
    assert metrics["mrr_at_k"] == 1.0
    assert metrics["ndcg_at_k"] == 1.0
    assert all(0.0 <= metrics[key] <= 1.0
               for key in ("recall_at_k", "mrr_at_k", "ndcg_at_k"))
