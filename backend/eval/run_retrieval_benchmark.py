from __future__ import annotations
import json
from pathlib import Path
from app.knowledge.evaluation import evaluate_retrieval
from app.knowledge.retrieval import hybrid_search

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "eval" / "retrieval_golden.json"
CORPUS = ROOT / "eval" / "retrieval_corpus.json"

def main() -> None:
    records = json.loads(CORPUS.read_text(encoding="utf-8"))
    metrics = evaluate_retrieval(
        str(DATASET), lambda query, k: hybrid_search(query, records, limit=k), k=5
    )
    print(json.dumps({
        "benchmark": "synthetic_saas_hybrid_retrieval_v1",
        "retrieval": "repository hybrid_search; lexical-only corpus fixture",
        **metrics,
    }, indent=2))

if __name__ == "__main__":
    main()
