from __future__ import annotations

import os
import re
from typing import Any


class SemanticEvaluationConfigurationError(RuntimeError):
    """Raised when a usable NLI model is not configured."""


def _claims(answer: str) -> list[str]:
    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\\s+|\\n+", answer.strip())
        if sentence.strip()
    ]


class CrossEncoderEntailmentEvaluator:
    """Score answer claims against cited evidence with a local NLI cross-encoder.

    The model must expose contradiction, entailment and neutral labels through
    its config.id2label. The evaluator does not treat lexical overlap as entailment.
    """

    def __init__(self, model_name: str | None = None, model: Any | None = None):
        self.model_name = model_name or os.getenv(
            "NLI_MODEL", "cross-encoder/nli-deberta-v3-base"
        )
        self._model = model

    def _load_model(self):
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as exc:
            raise SemanticEvaluationConfigurationError(
                "Install the 'eval' extra to run semantic faithfulness evaluation"
            ) from exc
        try:
            self._model = CrossEncoder(self.model_name, max_length=512)
        except Exception as exc:
            raise SemanticEvaluationConfigurationError(
                f"Could not load NLI model: {self.model_name}"
            ) from exc
        return self._model

    @staticmethod
    def _label_indices(model) -> dict[str, int]:
        config = getattr(getattr(model, "model", None), "config", None)
        labels = getattr(config, "id2label", None)
        if not isinstance(labels, dict):
            raise SemanticEvaluationConfigurationError(
                "NLI model must expose config.id2label"
            )
        normalized = {str(label).lower(): int(index) for index, label in labels.items()}
        indices = {}
        for name in ("entailment", "contradiction", "neutral"):
            match = next((index for label, index in normalized.items() if name in label), None)
            if match is None:
                raise SemanticEvaluationConfigurationError(
                    f"NLI model is missing the '{name}' label"
                )
            indices[name] = match
        return indices

    def evaluate(
        self,
        answer: str,
        cited_evidence: list[str],
        entailment_threshold: float = 0.70,
        contradiction_threshold: float = 0.30,
    ) -> dict:
        if not 0.0 <= entailment_threshold <= 1.0:
            raise ValueError("entailment_threshold must be between 0 and 1")
        if not 0.0 <= contradiction_threshold <= 1.0:
            raise ValueError("contradiction_threshold must be between 0 and 1")

        claims = _claims(answer)
        evidence = [item.strip() for item in cited_evidence if isinstance(item, str) and item.strip()]
        if not claims:
            return {
                "claim_count": 0, "supported_claim_count": 0, "claim_coverage": 0.0,
                "all_claims_supported": False, "method": "cross_encoder_nli",
                "model": self.model_name, "claims": [],
            }
        if not evidence:
            rows = [{
                "claim": claim, "supported": False, "entailment_probability": 0.0,
                "contradiction_probability": 0.0, "best_evidence_index": None,
            } for claim in claims]
            return {
                "claim_count": len(rows), "supported_claim_count": 0, "claim_coverage": 0.0,
                "all_claims_supported": False, "method": "cross_encoder_nli",
                "model": self.model_name, "claims": rows,
            }

        model = self._load_model()
        labels = self._label_indices(model)
        pairs = [(source, claim) for claim in claims for source in evidence]
        try:
            predictions = model.predict(pairs, apply_softmax=True, convert_to_numpy=True)
            scores = predictions.tolist() if hasattr(predictions, "tolist") else predictions
        except Exception as exc:
            raise RuntimeError("NLI model prediction failed") from exc

        if len(scores) != len(pairs):
            raise RuntimeError("NLI model returned an unexpected number of predictions")

        results = []
        for claim_index, claim in enumerate(claims):
            start = claim_index * len(evidence)
            candidates = scores[start:start + len(evidence)]
            if any(len(row) <= max(labels.values()) for row in candidates):
                raise RuntimeError("NLI model returned an unexpected label dimension")
            best_index = max(
                range(len(candidates)),
                key=lambda index: float(candidates[index][labels["entailment"]]),
            )
            best = candidates[best_index]
            entailment = float(best[labels["entailment"]])
            contradiction = float(best[labels["contradiction"]])
            results.append({
                "claim": claim,
                "supported": entailment >= entailment_threshold
                and contradiction < contradiction_threshold,
                "entailment_probability": round(entailment, 4),
                "contradiction_probability": round(contradiction, 4),
                "best_evidence_index": best_index,
            })

        supported = sum(1 for item in results if item["supported"])
        return {
            "claim_count": len(results),
            "supported_claim_count": supported,
            "claim_coverage": round(supported / len(results), 4),
            "all_claims_supported": supported == len(results),
            "method": "cross_encoder_nli",
            "model": self.model_name,
            "entailment_threshold": entailment_threshold,
            "contradiction_threshold": contradiction_threshold,
            "claims": results,
        }
