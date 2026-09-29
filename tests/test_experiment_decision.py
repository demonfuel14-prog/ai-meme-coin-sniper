from python.experiment_contract import (
    DECISION_ACCEPTED,
    DECISION_PENDING,
    DECISION_REJECTED,
)

from python.experiment_decision import (
    EXPERIMENT_DECISION_ENGINE_VERSION,
    evaluate_final_experiment_decision,
)


def _comparison(
    passed=True,
):
    return {
        "challenger_beats_champion": passed,
        "improvements": (
            2 if passed else 1
        ),
        "required_improvements": 2,
    }


def _requirements(
    ready=True,
):
    return {
        "ready": ready,
        "blocking_reasons": (
            []
            if ready
            else ["minimum_observations_not_met"]
        ),
    }


def _rejection(
    *,
    evaluated=True,
    automatic=False,
    reasons=None,
):
    return {
        "evaluated": evaluated,
        "automatic_rejection": automatic,
        "evidence_ready": True,
        "rejection_reasons": (
            reasons or []
        ),
    }


def test_comparison_pass_accepts():
    result = (
        evaluate_final_experiment_decision(
            comparison=_comparison(True),
            evidence_requirements=(
                _requirements(True)
            ),
            rejection_rules=_rejection(),
        )
    )

    assert (
        result["decision_engine_version"]
        == EXPERIMENT_DECISION_ENGINE_VERSION
    )
    assert result["decision_ready"] is True
    assert (
        result["decision"]
        == DECISION_ACCEPTED
    )
    assert result["comparison_passed"] is True
    assert (
        result["automatic_promotion_allowed"]
        is False
    )


def test_comparison_failure_rejects():
    result = (
        evaluate_final_experiment_decision(
            comparison=_comparison(False),
            evidence_requirements=(
                _requirements(True)
            ),
            rejection_rules=_rejection(),
        )
    )

    assert result["decision_ready"] is True
    assert (
        result["decision"]
        == DECISION_REJECTED
    )
    assert result["comparison_passed"] is False
    assert result["reasons"] == [
        "comparison_rule_failed"
    ]


def test_automatic_rejection_vetoes_pass():
    result = (
        evaluate_final_experiment_decision(
            comparison=_comparison(True),
            evidence_requirements=(
                _requirements(True)
            ),
            rejection_rules=_rejection(
                automatic=True,
                reasons=[
                    "risk_return_regression"
                ],
            ),
        )
    )

    assert result["decision_ready"] is True
    assert (
        result["decision"]
        == DECISION_REJECTED
    )
    assert (
        result["automatic_rejection"]
        is True
    )
    assert result["reasons"] == [
        "automatic_rejection",
        "risk_return_regression",
    ]


def test_unready_evidence_stays_pending():
    result = (
        evaluate_final_experiment_decision(
            comparison=_comparison(True),
            evidence_requirements=(
                _requirements(False)
            ),
            rejection_rules=_rejection(),
        )
    )

    assert result["decision_ready"] is False
    assert (
        result["decision"]
        == DECISION_PENDING
    )
    assert result["evidence_ready"] is False
    assert result["reasons"] == [
        "evidence_not_ready"
    ]


def test_unevaluated_rejection_rules_stay_pending():
    result = (
        evaluate_final_experiment_decision(
            comparison=_comparison(True),
            evidence_requirements=(
                _requirements(True)
            ),
            rejection_rules=_rejection(
                evaluated=False
            ),
        )
    )

    assert result["decision_ready"] is False
    assert (
        result["decision"]
        == DECISION_PENDING
    )
    assert result["reasons"] == [
        "rejection_rules_not_evaluated"
    ]


def test_missing_comparison_result_stays_pending():
    result = (
        evaluate_final_experiment_decision(
            comparison={},
            evidence_requirements=(
                _requirements(True)
            ),
            rejection_rules=_rejection(),
        )
    )

    assert result["decision_ready"] is False
    assert (
        result["decision"]
        == DECISION_PENDING
    )
    assert result["reasons"] == [
        "invalid_comparison_result"
    ]


def test_rejection_reasons_are_preserved():
    result = (
        evaluate_final_experiment_decision(
            comparison=_comparison(True),
            evidence_requirements=(
                _requirements(True)
            ),
            rejection_rules=_rejection(
                automatic=True,
                reasons=[
                    (
                        "statistically_supported_"
                        "mean_pnl_regression"
                    ),
                    "negative_pnl_regression",
                ],
            ),
        )
    )

    assert result["reasons"] == [
        "automatic_rejection",
        (
            "statistically_supported_"
            "mean_pnl_regression"
        ),
        "negative_pnl_regression",
    ]


def test_every_final_decision_disables_auto_promotion():
    accepted = (
        evaluate_final_experiment_decision(
            comparison=_comparison(True),
            evidence_requirements=(
                _requirements(True)
            ),
            rejection_rules=_rejection(),
        )
    )

    rejected = (
        evaluate_final_experiment_decision(
            comparison=_comparison(False),
            evidence_requirements=(
                _requirements(True)
            ),
            rejection_rules=_rejection(),
        )
    )

    assert (
        accepted[
            "automatic_promotion_allowed"
        ]
        is False
    )

    assert (
        rejected[
            "automatic_promotion_allowed"
        ]
        is False
    )
