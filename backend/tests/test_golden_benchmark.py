import json
from pathlib import Path
from app.knowledge.evaluation import evaluate_retrieval
from app.knowledge.retrieval import hybrid_search

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "eval" / "retrieval_golden.json"
CORPUS = ROOT / "eval" / "retrieval_corpus.json"

def test_golden_dataset_has_125_valid_cases_and_known_documents():
    cases = json.loads(DATASET.read_text(encoding="utf-8"))
    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
    known_ids = {item["id"] for item in corpus}
    assert len(cases) == 125
    assert len({case["id"] for case in cases}) == 125
    assert all(case["query"].strip() and case["expected_document_ids"] for case in cases)
    assert all(set(case["expected_document_ids"]) <= known_ids for case in cases)

def test_synthetic_hybrid_retrieval_benchmark_runs_and_reports_metrics():
    records = json.loads(CORPUS.read_text(encoding="utf-8"))
    metrics = evaluate_retrieval(
        str(DATASET), lambda query, k: hybrid_search(query, records, limit=k), k=5
    )
    assert metrics["cases"] == 125
    assert metrics["k"] == 5
    assert all(0.0 <= metrics[key] <= 1.0 for key in
               ("recall_at_k", "mrr_at_k", "ndcg_at_k"))
