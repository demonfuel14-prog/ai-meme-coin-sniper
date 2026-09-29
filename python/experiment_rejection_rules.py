"""Deterministic automatic rejection rules for Phase 4 experiments."""

from typing import Any


EXPERIMENT_REJECTION_RULES_VERSION = (
    "experiment_rejection_rules_v1"
)


def evaluate_experiment_rejection_rules(
    *,
    comparison: dict[str, Any],
    evidence_requirements: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate rejection-only safeguards for a Challenger experiment."""

    rejection_reasons: list[str] = []

    evidence_ready = (
        evidence_requirements.get("ready") is True
    )

    if not evidence_ready:
        return {
            "rules_version": (
                EXPERIMENT_REJECTION_RULES_VERSION
            ),
            "evaluated": False,
            "automatic_rejection": False,
            "evidence_ready": False,
            "rejection_reasons": [],
        }

    statistical_evidence = comparison.get(
        "statistical_evidence"
    )

    if not isinstance(statistical_evidence, dict):
        statistical_evidence = {}

    interval = statistical_evidence.get(
        "mean_pnl_confidence_interval"
    )

    if not isinstance(interval, dict):
        interval = {}

    if interval.get("available") is True:
        upper_usd = interval.get("upper_usd")

        if (
            isinstance(upper_usd, (int, float))
            and upper_usd < 0.0
        ):
            rejection_reasons.append(
                "statistically_supported_mean_pnl_regression"
            )

    performance_metrics = comparison.get(
        "performance_metrics"
    )

    if not isinstance(performance_metrics, dict):
        performance_metrics = {}

    champion_metrics = performance_metrics.get(
        "champion"
    )

    challenger_metrics = performance_metrics.get(
        "challenger"
    )

    if not isinstance(champion_metrics, dict):
        champion_metrics = {}

    if not isinstance(challenger_metrics, dict):
        challenger_metrics = {}

    champion_pnl = champion_metrics.get(
        "total_pnl_usd"
    )

    challenger_pnl = challenger_metrics.get(
        "total_pnl_usd"
    )

    if (
        isinstance(champion_pnl, (int, float))
        and isinstance(challenger_pnl, (int, float))
        and champion_pnl >= 0.0
        and challenger_pnl < 0.0
    ):
        rejection_reasons.append(
            "negative_pnl_regression"
        )

    champion_drawdown = champion_metrics.get(
        "max_drawdown_usd"
    )

    challenger_drawdown = challenger_metrics.get(
        "max_drawdown_usd"
    )

    if (
        isinstance(champion_pnl, (int, float))
        and isinstance(challenger_pnl, (int, float))
        and isinstance(champion_drawdown, (int, float))
        and isinstance(challenger_drawdown, (int, float))
        and challenger_pnl < champion_pnl
        and challenger_drawdown > champion_drawdown
    ):
        rejection_reasons.append(
            "risk_return_regression"
        )

    return {
        "rules_version": (
            EXPERIMENT_REJECTION_RULES_VERSION
        ),
        "evaluated": True,
        "automatic_rejection": bool(
            rejection_reasons
        ),
        "evidence_ready": True,
        "rejection_reasons": rejection_reasons,
    }
