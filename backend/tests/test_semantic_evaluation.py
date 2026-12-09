import pytest

from app.knowledge.semantic_evaluation import (
    CrossEncoderEntailmentEvaluator,
    SemanticEvaluationConfigurationError,
)


class FakeNLIModel:
    def __init__(self, rows):
        self.model = type("Model", (), {
            "config": type("Config", (), {
                "id2label": {0: "contradiction", 1: "entailment", 2: "neutral"}
            })()
        })()
        self.rows = rows
        self.seen_pairs = None

    def predict(self, pairs, apply_softmax, convert_to_numpy):
        assert apply_softmax is True
        assert convert_to_numpy is True
        self.seen_pairs = pairs
        return self.rows


def test_nli_evaluator_supports_claim_when_evidence_entails_it():
    model = FakeNLIModel([[0.03, 0.94, 0.03]])
    result = CrossEncoderEntailmentEvaluator(model=model).evaluate(
        "Administrators can enable SSO.",
        ["Administrators can enable SSO from Workspace Security settings."],
    )
    assert result["method"] == "cross_encoder_nli"
    assert result["all_claims_supported"] is True
    assert result["claims"][0]["best_evidence_index"] == 0
    assert result["claims"][0]["entailment_probability"] == 0.94


def test_nli_evaluator_rejects_contradicted_and_neutral_claims():
    model = FakeNLIModel([[0.91, 0.04, 0.05], [0.05, 0.10, 0.85], [0.05, 0.08, 0.87], [0.05, 0.08, 0.87]])
    result = CrossEncoderEntailmentEvaluator(model=model).evaluate(
        "The product launches tomorrow. A refund is always automatic.",
        ["The product launch date is not announced.",
         "Refund requests require billing administrator review."],
    )
    assert result["supported_claim_count"] == 0
    assert result["all_claims_supported"] is False


def test_nli_evaluator_uses_best_of_multiple_cited_evidence():
    model = FakeNLIModel([[0.10, 0.20, 0.70], [0.02, 0.93, 0.05]])
    result = CrossEncoderEntailmentEvaluator(model=model).evaluate(
        "Users can revoke sessions.",
        ["Billing details are available in Admin Billing.",
         "Users can revoke sessions from Security settings."],
    )
    assert result["claims"][0]["best_evidence_index"] == 1
    assert result["all_claims_supported"] is True
    assert len(model.seen_pairs) == 2


def test_nli_evaluator_fails_closed_without_evidence():
    result = CrossEncoderEntailmentEvaluator(model=object()).evaluate(
        "The product launches tomorrow.", []
    )
    assert result["all_claims_supported"] is False
    assert result["claim_coverage"] == 0.0


def test_nli_evaluator_validates_thresholds():
    with pytest.raises(ValueError, match="entailment_threshold"):
        CrossEncoderEntailmentEvaluator(model=object()).evaluate(
            "A claim.", ["Evidence."], entailment_threshold=1.1
        )


def test_nli_evaluator_requires_semantic_label_names():
    model = type("Model", (), {
        "model": type("Inner", (), {
            "config": type("Config", (), {"id2label": {0: "LABEL_0", 1: "LABEL_1"}})()
        })()
    })()
    with pytest.raises(SemanticEvaluationConfigurationError, match="missing"):
        CrossEncoderEntailmentEvaluator(model=model).evaluate("A claim.", ["Evidence."])
