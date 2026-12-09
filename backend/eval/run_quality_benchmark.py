from __future__ import annotations

import json
import platform
from datetime import datetime, timezone
from pathlib import Path

from app.knowledge.evaluation import evaluate_claim_support

ROOT = Path(__file__).resolve().parent
DATASET = ROOT / "answer_grounding_golden.json"


def evaluate_cases(dataset: dict) -> dict:
    cases = dataset["cases"]
    outcomes = []
    for case in cases:
        result = evaluate_claim_support(case["answer"], case["evidence"])
        actual = bool(result["all_claims_supported"])
        outcomes.append({
            "id": case["id"],
            "expected_supported": bool(case["expected_supported"]),
            "actual_supported": actual,
            "passed": actual == bool(case["expected_supported"]),
            "claim_count": result["claim_count"],
            "claim_coverage": result["claim_coverage"],
        })
    supported = [item for item in outcomes if item["expected_supported"]]
    unsupported = [item for item in outcomes if not item["expected_supported"]]
    correct = sum(1 for item in outcomes if item["passed"])
    return {
        "cases": len(outcomes),
        "correct_cases": correct,
        "accuracy": round(correct / len(outcomes), 4) if outcomes else 0.0,
        "supported_case_acceptance_rate": round(sum(1 for item in supported if item["actual_supported"]) / len(supported), 4) if supported else 0.0,
        "unsupported_case_rejection_rate": round(sum(1 for item in unsupported if not item["actual_supported"]) / len(unsupported), 4) if unsupported else 0.0,
        "failures": [item["id"] for item in outcomes if not item["passed"]],
        "outcomes": outcomes,
    }


def main() -> None:
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    result = evaluate_cases(dataset)
    report = {
        "benchmark": "synthetic_answer_grounding_v1",
        "dataset_version": dataset["version"],
        "method": dataset["method"],
        "evaluator": "app.knowledge.evaluation.evaluate_claim_support",
        "configuration": {"min_token_coverage": 0.2},
        "python_version": platform.python_version(),
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        **result,
    }
    print(json.dumps(report, indent=2))
    if result["failures"] or result["accuracy"] < 1.0:
        raise SystemExit("Answer-grounding regression gate failed.")


if __name__ == "__main__":
    main()
