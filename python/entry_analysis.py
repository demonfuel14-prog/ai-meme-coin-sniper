"""Entry-quality analysis for the Phase 3 Learning Engine.

This module is descriptive only. It analyzes entry execution patterns
for completed paper trades and summarizes failed simulated buy
executions. It does not modify strategies, thresholds, or trades.

Historical candidates rejected before execution are not currently
persisted with outcome data, so they are reported as unavailable
rather than inferred.
"""

from __future__ import annotations

import math
from statistics import mean, median
from typing import Any


ENTRY_ANALYSIS_VERSION = "entry_analysis_v1"


def _numeric(value: Any) -> float | None:
    if value is None:
        return None

    if isinstance(value, bool):
        return 1.0 if value else 0.0

    try:
        number = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(number):
        return None

    return number


def _summarize_group(
    observations: list[dict[str, Any]],
) -> dict[str, Any]:
    pnls = [
        pnl
        for observation in observations
        if (
            pnl := _numeric(
                observation.get("realized_pnl_usd")
            )
        )
        is not None
    ]

    winners = sum(
        1
        for observation in observations
        if observation.get("outcome") == "win"
    )
    losers = sum(
        1
        for observation in observations
        if observation.get("outcome") == "loss"
    )
    breakeven = sum(
        1
        for observation in observations
        if observation.get("outcome") == "breakeven"
    )

    decided = winners + losers + breakeven

    return {
        "samples": len(observations),
        "pnl_samples": len(pnls),
        "winners": winners,
        "losers": losers,
        "breakeven": breakeven,
        "win_rate_pct": (
            winners / decided * 100.0
            if decided
            else None
        ),
        "total_pnl_usd": (
            sum(pnls)
            if pnls
            else None
        ),
        "average_pnl_usd": (
            mean(pnls)
            if pnls
            else None
        ),
        "median_pnl_usd": (
            median(pnls)
            if pnls
            else None
        ),
    }


def analyze_signal_to_entry_movement(
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    observations: list[dict[str, Any]] = []

    for row in rows:
        features = row.get("features") or {}
        labels = row.get("labels") or {}

        signal_price = _numeric(
            features.get("market_price_at_signal")
        )
        entry_price = _numeric(
            features.get("entry_price")
        )

        if (
            signal_price is None
            or signal_price <= 0
            or entry_price is None
        ):
            continue

        movement_pct = (
            (entry_price - signal_price)
            / signal_price
            * 100.0
        )

        observations.append(
            {
                "movement_pct": movement_pct,
                "outcome": labels.get("outcome"),
                "realized_pnl_usd":
                    labels.get("realized_pnl_usd"),
            }
        )

    adverse = [
        observation
        for observation in observations
        if observation["movement_pct"] > 0
    ]
    favorable = [
        observation
        for observation in observations
        if observation["movement_pct"] < 0
    ]
    flat = [
        observation
        for observation in observations
        if observation["movement_pct"] == 0
    ]

    movement_values = [
        observation["movement_pct"]
        for observation in observations
    ]

    result = {
        "total_rows": len(rows),
        "available": len(observations),
        "missing": len(rows) - len(observations),
        "coverage_pct": (
            len(observations) / len(rows) * 100.0
            if rows
            else 0.0
        ),
        "average_movement_pct": (
            mean(movement_values)
            if movement_values
            else None
        ),
        "median_movement_pct": (
            median(movement_values)
            if movement_values
            else None
        ),
        "favorable_fill": _summarize_group(
            favorable
        ),
        "flat_fill": _summarize_group(
            flat
        ),
        "adverse_fill": _summarize_group(
            adverse
        ),
    }

    return result


def analyze_partial_fill_pattern(
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    partial: list[dict[str, Any]] = []
    full: list[dict[str, Any]] = []
    unknown: list[dict[str, Any]] = []

    for row in rows:
        features = row.get("features") or {}
        labels = row.get("labels") or {}

        observation = {
            "outcome": labels.get("outcome"),
            "realized_pnl_usd":
                labels.get("realized_pnl_usd"),
        }

        partial_fill = features.get(
            "entry_partial_fill"
        )

        if partial_fill is True:
            partial.append(observation)
        elif partial_fill is False:
            full.append(observation)
        else:
            unknown.append(observation)

    return {
        "total_rows": len(rows),
        "known": len(partial) + len(full),
        "unknown": len(unknown),
        "partial_fill": _summarize_group(
            partial
        ),
        "full_fill": _summarize_group(
            full
        ),
    }


def analyze_failed_buy_executions(
    execution_records: list[dict[str, Any]],
) -> dict[str, Any]:
    buys = [
        record
        for record in execution_records
        if record.get("side") == "buy"
    ]

    successful = [
        record
        for record in buys
        if record.get("success") is True
    ]

    failed = [
        record
        for record in buys
        if record.get("success") is False
    ]

    failure_reasons: dict[str, int] = {}

    for record in failed:
        reason = (
            record.get("failure_reason")
            or "unknown"
        )

        reason = str(reason)

        failure_reasons[reason] = (
            failure_reasons.get(reason, 0)
            + 1
        )

    failed_latencies = [
        latency
        for record in failed
        if (
            latency := _numeric(
                record.get("latency_ms")
            )
        )
        is not None
    ]

    failed_requested_usd = [
        requested
        for record in failed
        if (
            requested := _numeric(
                record.get("requested_usd")
            )
        )
        is not None
    ]

    return {
        "execution_records": len(
            execution_records
        ),
        "buy_attempts": len(buys),
        "successful_buys": len(successful),
        "failed_buys": len(failed),
        "failure_rate_pct": (
            len(failed) / len(buys) * 100.0
            if buys
            else 0.0
        ),
        "failure_reasons": failure_reasons,
        "failed_average_latency_ms": (
            mean(failed_latencies)
            if failed_latencies
            else None
        ),
        "failed_median_latency_ms": (
            median(failed_latencies)
            if failed_latencies
            else None
        ),
        "failed_average_requested_usd": (
            mean(failed_requested_usd)
            if failed_requested_usd
            else None
        ),
        "token_context_available": False,
        "outcome_linkage_available": False,
    }


def analyze_entry_quality(
    dataset: dict[str, Any],
    execution_records: list[dict[str, Any]]
    | None = None,
) -> dict[str, Any]:
    rows = dataset.get("rows") or []

    if execution_records is None:
        execution_records = []

    return {
        "analysis_version":
            ENTRY_ANALYSIS_VERSION,
        "dataset_schema_version":
            dataset.get("schema_version"),
        "rows_analyzed": len(rows),
        "signal_to_entry_movement":
            analyze_signal_to_entry_movement(
                rows
            ),
        "partial_fill_pattern":
            analyze_partial_fill_pattern(
                rows
            ),
        "failed_buy_executions":
            analyze_failed_buy_executions(
                execution_records
            ),
        "pre_execution_rejected_signals": {
            "available": False,
            "outcome_linkage_available": False,
            "reason": (
                "Historical candidates rejected before "
                "execution are not persisted with enough "
                "information to determine later outcomes."
            ),
        },
    }
