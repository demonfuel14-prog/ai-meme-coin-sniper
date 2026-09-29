"""Read-only Phase 4 experiment dashboard snapshot."""

from typing import Any

from python.experiment_contract import (
    AUTOMATIC_PROMOTION_ALLOWED,
    EXPERIMENT_CAN_MUTATE_CHAMPION,
    PROMOTION_STATUS_PENDING_MANUAL,
    REAL_MONEY_EXECUTION_ALLOWED,
    TEST_STATUS_DRAINING,
    TEST_STATUS_EVALUATION_READY,
    TEST_STATUS_TESTING,
)


EXPERIMENT_DASHBOARD_VERSION = (
    "experiment_dashboard_v1"
)


def _safe_dict(
    value: Any,
) -> dict[str, Any]:
    return (
        value
        if isinstance(value, dict)
        else {}
    )


def _safe_int(
    value: Any,
) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def build_experiment_dashboard_snapshot(
    *,
    state: dict[str, Any] | None,
    history_summary: dict[str, Any] | None,
    latest_result: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build a compact read-only Phase 4 dashboard payload."""

    state_data = _safe_dict(
        state
    )

    latest_data = _safe_dict(
        latest_result
    )

    summary = _safe_dict(
        history_summary
    )

    primary = (
        state_data
        or latest_data
    )

    sample = _safe_dict(
        latest_data.get(
            "observation_sample"
        )
    )

    evidence = _safe_dict(
        primary.get(
            "evidence_requirements"
        )
    )

    if not evidence:
        evidence = _safe_dict(
            latest_data.get(
                "evidence_requirements"
            )
        )

    decision_engine = _safe_dict(
        primary.get(
            "decision_engine"
        )
    )

    if not decision_engine:
        decision_engine = _safe_dict(
            latest_data.get(
                "decision_engine"
            )
        )

    rejection_rules = _safe_dict(
        primary.get(
            "rejection_rules"
        )
    )

    if not rejection_rules:
        rejection_rules = _safe_dict(
            latest_data.get(
                "rejection_rules"
            )
        )

    observations = _safe_int(
        primary.get(
            "observations",
            sample.get(
                "observations",
                0,
            ),
        )
    )

    minimum_observations = _safe_int(
        primary.get(
            "minimum_observations",
            sample.get(
                "minimum_observations",
                0,
            ),
        )
    )

    progress_pct = 0.0

    if minimum_observations > 0:
        progress_pct = min(
            100.0,
            (
                observations
                / minimum_observations
            )
            * 100.0,
        )

    status = (
        primary.get("status")
        or latest_data.get(
            "status"
        )
    )

    decision = (
        primary.get("decision")
        or latest_data.get(
            "decision"
        )
    )

    promotion_status = (
        primary.get(
            "promotion_status"
        )
        or latest_data.get(
            "promotion_status"
        )
    )

    evidence_ready = (
        evidence.get("ready")
    )

    if evidence_ready is None:
        evidence_ready = (
            primary.get(
                "evidence_ready_for_evaluation"
            )
        )

    blocking_reasons = (
        evidence.get(
            "blocking_reasons",
            [],
        )
    )

    if not isinstance(
        blocking_reasons,
        list,
    ):
        blocking_reasons = []

    decision_reasons = (
        decision_engine.get(
            "reasons",
            [],
        )
    )

    if not isinstance(
        decision_reasons,
        list,
    ):
        decision_reasons = []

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

    active = status in {
        TEST_STATUS_TESTING,
        TEST_STATUS_DRAINING,
        TEST_STATUS_EVALUATION_READY,
    }

    return {
        "dashboard_version": (
            EXPERIMENT_DASHBOARD_VERSION
        ),

        "available": bool(
            state_data
            or latest_data
        ),

        "active": active,

        "status": status,

        "test_id": (
            primary.get(
                "test_id"
            )
            or latest_data.get(
                "test_id"
            )
        ),

        "proposal_id": (
            primary.get(
                "proposal_id"
            )
            or latest_data.get(
                "proposal_id"
            )
        ),

        "champion_version": (
            primary.get(
                "champion_version"
            )
            or latest_data.get(
                "champion_version"
            )
        ),

        "challenger_version": (
            primary.get(
                "challenger_version"
            )
            or latest_data.get(
                "challenger_version"
            )
        ),

        "observations": (
            observations
        ),

        "minimum_observations": (
            minimum_observations
        ),

        "observation_progress_pct": (
            round(
                progress_pct,
                1,
            )
        ),

        "sample_frozen": bool(
            primary.get(
                "observation_sample_frozen",
                sample.get(
                    "sample_frozen",
                    False,
                ),
            )
        ),

        "drain_complete": bool(
            primary.get(
                "drain_complete",
                _safe_dict(
                    latest_data.get(
                        "draining"
                    )
                ).get(
                    "completed_at"
                ),
            )
        ),

        "evidence_ready": (
            evidence_ready
            is True
        ),

        "evidence_blockers": [
            reason
            for reason
            in blocking_reasons
            if isinstance(
                reason,
                str,
            )
        ],

        "champion_closed_trades": (
            evidence.get(
                "champion_closed_trades"
            )
        ),

        "challenger_closed_trades": (
            evidence.get(
                "challenger_closed_trades"
            )
        ),

        "minimum_closed_trades_per_arm": (
            evidence.get(
                "minimum_closed_trades_per_arm"
            )
        ),

        "statistical_interval_available": (
            evidence.get(
                "statistical_interval_available"
            )
            is True
        ),

        "decision": decision,

        "decision_ready": (
            decision_engine.get(
                "decision_ready"
            )
            is True
        ),

        "decision_reasons": [
            reason
            for reason
            in decision_reasons
            if isinstance(
                reason,
                str,
            )
        ],

        "automatic_rejection": (
            rejection_rules.get(
                "automatic_rejection"
            )
            is True
        ),

        "rejection_reasons": [
            reason
            for reason
            in rejection_reasons
            if isinstance(
                reason,
                str,
            )
        ],

        "promotion_status": (
            promotion_status
        ),

        "manual_promotion_pending": (
            promotion_status
            == PROMOTION_STATUS_PENDING_MANUAL
        ),

        "automatic_promotion_allowed": (
            AUTOMATIC_PROMOTION_ALLOWED
        ),

        "experiment_can_mutate_champion": (
            EXPERIMENT_CAN_MUTATE_CHAMPION
        ),

        "real_money_execution_allowed": (
            REAL_MONEY_EXECUTION_ALLOWED
        ),

        "history": {
            "total_experiments": (
                _safe_int(
                    summary.get(
                        "total_experiments"
                    )
                )
            ),

            "accepted": (
                _safe_int(
                    summary.get(
                        "accepted"
                    )
                )
            ),

            "rejected": (
                _safe_int(
                    summary.get(
                        "rejected"
                    )
                )
            ),

            "acceptance_rate": (
                summary.get(
                    "acceptance_rate",
                    0.0,
                )
            ),

            "latest_test_id": (
                summary.get(
                    "latest_test_id"
                )
            ),

            "latest_decision": (
                summary.get(
                    "latest_decision"
                )
            ),

            "latest_decided_at": (
                summary.get(
                    "latest_decided_at"
                )
            ),
        },
    }
