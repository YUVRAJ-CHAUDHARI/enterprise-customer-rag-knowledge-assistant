from __future__ import annotations

import json
import os
from pathlib import Path

from app.knowledge.semantic_evaluation import CrossEncoderEntailmentEvaluator

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "eval" / "answer_faithfulness_golden.json"


def main() -> int:
    cases = json.loads(DATASET.read_text(encoding="utf-8"))
    evaluator = CrossEncoderEntailmentEvaluator()
    rows = []
    for case in cases:
        result = evaluator.evaluate(case["answer"], case["cited_evidence"])
        expected = bool(case["expected_all_claims_supported"])
        rows.append({
            "id": case["id"],
            "expected": expected,
            "predicted": result["all_claims_supported"],
            "claim_coverage": result["claim_coverage"],
            "claims": result["claims"],
        })

    correct = sum(row["expected"] == row["predicted"] for row in rows)
    false_accepts = sum(not row["expected"] and row["predicted"] for row in rows)
    negative_cases = sum(not row["expected"] for row in rows)
    summary = {
        "benchmark": "synthetic_answer_faithfulness_nli_v1",
        "model": evaluator.model_name,
        "cases": len(rows),
        "accuracy": correct / max(len(rows), 1),
        "false_acceptance_rate": false_accepts / max(negative_cases, 1),
        "minimum_accuracy": float(os.getenv("NLI_MIN_ACCURACY", "0.80")),
        "maximum_false_acceptance_rate": float(os.getenv("NLI_MAX_FALSE_ACCEPTANCE_RATE", "0.20")),
        "results": rows,
        "limitations": [
            "Synthetic benchmark labels are not a substitute for human review.",
            "NLI scores are a screening signal, not a formal proof of factual correctness.",
            "Validate thresholds against domain-specific, human-adjudicated examples before release.",
        ],
    }
    print(json.dumps(summary, indent=2))
    passed = (
        summary["accuracy"] >= summary["minimum_accuracy"]
        and summary["false_acceptance_rate"] <= summary["maximum_false_acceptance_rate"]
    )
    print("Semantic faithfulness gate: " + ("PASS" if passed else "FAIL"))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
