"""Minimum evidence requirements for Phase 4 experiments."""

from typing import Any

from python.experiment_evidence import (
    calculate_experiment_evidence,
)


EXPERIMENT_EVIDENCE_REQUIREMENTS_VERSION = (
    "experiment_evidence_requirements_v1"
)

MIN_EXPERIMENT_OBSERVATIONS = 100
MIN_CLOSED_TRADES_PER_ARM = 10


def assess_experiment_evidence_requirements(
    *,
    observations: int,
    observation_sample_frozen: bool,
    drain_complete: bool,
    champion_summary: dict[str, Any],
    challenger_summary: dict[str, Any],
) -> dict[str, Any]:
    """Assess whether an experiment has enough evidence for evaluation."""

    evidence = calculate_experiment_evidence(
        champion_summary,
        challenger_summary,
    )

    champion_trades = int(
        evidence["champion"]["trade_count"]
    )
    challenger_trades = int(
        evidence["challenger"]["trade_count"]
    )

    blocking_reasons: list[str] = []

    if observations < MIN_EXPERIMENT_OBSERVATIONS:
        blocking_reasons.append(
            "minimum_observations_not_met"
        )

    if not observation_sample_frozen:
        blocking_reasons.append(
            "observation_sample_not_frozen"
        )

    if not drain_complete:
        blocking_reasons.append(
            "drain_not_complete"
        )

    if champion_trades < MIN_CLOSED_TRADES_PER_ARM:
        blocking_reasons.append(
            "insufficient_champion_closed_trades"
        )

    if challenger_trades < MIN_CLOSED_TRADES_PER_ARM:
        blocking_reasons.append(
            "insufficient_challenger_closed_trades"
        )

    interval_available = bool(
        evidence[
            "mean_pnl_confidence_interval"
        ]["available"]
    )

    if not interval_available:
        blocking_reasons.append(
            "statistical_interval_unavailable"
        )

    return {
        "requirements_version": (
            EXPERIMENT_EVIDENCE_REQUIREMENTS_VERSION
        ),
        "ready": not blocking_reasons,
        "observations": observations,
        "minimum_observations": (
            MIN_EXPERIMENT_OBSERVATIONS
        ),
        "observation_sample_frozen": bool(
            observation_sample_frozen
        ),
        "drain_complete": bool(
            drain_complete
        ),
        "champion_closed_trades": champion_trades,
        "challenger_closed_trades": challenger_trades,
        "minimum_closed_trades_per_arm": (
            MIN_CLOSED_TRADES_PER_ARM
        ),
        "statistical_interval_available": (
            interval_available
        ),
        "blocking_reasons": blocking_reasons,
    }
