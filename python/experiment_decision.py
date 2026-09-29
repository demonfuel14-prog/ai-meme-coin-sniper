"""Final Phase 4 Challenger experiment decision engine."""

from typing import Any

from python.experiment_contract import (
    AUTOMATIC_PROMOTION_ALLOWED,
    DECISION_ACCEPTED,
    DECISION_PENDING,
    DECISION_REJECTED,
)


EXPERIMENT_DECISION_ENGINE_VERSION = (
    "experiment_decision_engine_v1"
)


def evaluate_final_experiment_decision(
    *,
    comparison: dict[str, Any],
    evidence_requirements: dict[str, Any],
    rejection_rules: dict[str, Any],
) -> dict[str, Any]:
    """Return the deterministic final experiment decision."""

    result = {
        "decision_engine_version": (
            EXPERIMENT_DECISION_ENGINE_VERSION
        ),
        "decision_ready": False,
        "decision": DECISION_PENDING,
        "evidence_ready": False,
        "automatic_rejection": False,
        "comparison_passed": None,
        "automatic_promotion_allowed": (
            AUTOMATIC_PROMOTION_ALLOWED
        ),
        "reasons": [],
    }

    if not all(
        isinstance(value, dict)
        for value in (
            comparison,
            evidence_requirements,
            rejection_rules,
        )
    ):
        result["reasons"] = [
            "invalid_decision_inputs"
        ]
        return result

    evidence_ready = (
        evidence_requirements.get("ready")
        is True
    )

    result["evidence_ready"] = (
        evidence_ready
    )

    if not evidence_ready:
        result["reasons"] = [
            "evidence_not_ready"
        ]
        return result

    if (
        rejection_rules.get("evaluated")
        is not True
    ):
        result["reasons"] = [
            "rejection_rules_not_evaluated"
        ]
        return result

    automatic_rejection = (
        rejection_rules.get(
            "automatic_rejection"
        )
        is True
    )

    result["automatic_rejection"] = (
        automatic_rejection
    )

    if automatic_rejection:
        rejection_reasons = (
            rejection_rules.get(
                "rejection_reasons",
                [],
            )
        )

        if not isinstance(
            rejection_reasons,
            list,
        ):
            rejection_reasons = []

        result["decision_ready"] = True
        result["decision"] = (
            DECISION_REJECTED
        )
        result["reasons"] = [
            "automatic_rejection",
            *[
                reason
                for reason in rejection_reasons
                if isinstance(reason, str)
            ],
        ]

        return result

    comparison_passed = comparison.get(
        "challenger_beats_champion"
    )

    if not isinstance(
        comparison_passed,
        bool,
    ):
        result["reasons"] = [
            "invalid_comparison_result"
        ]
        return result

    result["comparison_passed"] = (
        comparison_passed
    )
    result["decision_ready"] = True

    if comparison_passed:
        result["decision"] = (
            DECISION_ACCEPTED
        )
        result["reasons"] = [
            "comparison_rule_passed"
        ]
    else:
        result["decision"] = (
            DECISION_REJECTED
        )
        result["reasons"] = [
            "comparison_rule_failed"
        ]

    return result
