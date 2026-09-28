"""Phase 3 stop-loss / take-profit performance analysis.

Descriptive only. This module measures historical exit outcomes.
It does not change stop-losses, take-profits, the Champion strategy,
or any execution settings.
"""

from __future__ import annotations

import math
from statistics import mean, median
from typing import Any


EXIT_ANALYSIS_VERSION = "exit_analysis_v1"

STOP_LOSS_REASON = "simulated stop-loss"
TAKE_PROFIT_REASON = "simulated take-profit"


def _numeric(value: Any) -> float | None:
    if value is None:
        return None

    try:
        number = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(number):
        return None

    return number


def _reason(value: Any) -> str:
    if value is None:
        return "unknown"

    text = str(value).strip()

    return text if text else "unknown"


def summarize_exit_reason(
    rows: list[dict[str, Any]],
    exit_reason: str,
) -> dict[str, Any]:
    matching_rows = []

    for row in rows:
        labels = row.get("labels") or {}

        if _reason(labels.get("exit_reason")) == exit_reason:
            matching_rows.append(row)

    pnl_values = []
    pnl_pct_values = []

    winners = 0
    losers = 0
    breakeven = 0

    for row in matching_rows:
        labels = row.get("labels") or {}

        pnl = _numeric(
            labels.get("realized_pnl_usd")
        )

        pnl_pct = _numeric(
            labels.get("realized_pnl_pct")
        )

        if pnl is None:
            continue

        pnl_values.append(pnl)

        if pnl_pct is not None:
            pnl_pct_values.append(pnl_pct)

        if pnl > 0:
            winners += 1
        elif pnl < 0:
            losers += 1
        else:
            breakeven += 1

    gross_profit = sum(
        pnl
        for pnl in pnl_values
        if pnl > 0
    )

    gross_loss = abs(
        sum(
            pnl
            for pnl in pnl_values
            if pnl < 0
        )
    )

    profit_factor = None

    if gross_loss > 0:
        profit_factor = (
            gross_profit / gross_loss
        )

    usable = len(pnl_values)

    return {
        "exit_reason": exit_reason,
        "trades": len(matching_rows),
        "pnl_samples": usable,
        "missing_pnl": (
            len(matching_rows) - usable
        ),
        "winners": winners,
        "losers": losers,
        "breakeven": breakeven,
        "win_rate_pct": (
            winners / usable * 100
            if usable
            else None
        ),
        "total_pnl_usd": (
            sum(pnl_values)
            if pnl_values
            else None
        ),
        "average_pnl_usd": (
            mean(pnl_values)
            if pnl_values
            else None
        ),
        "median_pnl_usd": (
            median(pnl_values)
            if pnl_values
            else None
        ),
        "average_pnl_pct": (
            mean(pnl_pct_values)
            if pnl_pct_values
            else None
        ),
        "median_pnl_pct": (
            median(pnl_pct_values)
            if pnl_pct_values
            else None
        ),
        "gross_profit_usd": gross_profit,
        "gross_loss_usd": gross_loss,
        "profit_factor": profit_factor,
    }


def analyze_exit_performance(
    dataset: dict[str, Any],
) -> dict[str, Any]:
    rows = dataset.get("rows") or []

    reasons = sorted(
        {
            _reason(
                (row.get("labels") or {}).get(
                    "exit_reason"
                )
            )
            for row in rows
        }
    )

    by_reason = {
        reason: summarize_exit_reason(
            rows,
            reason,
        )
        for reason in reasons
    }

    stop_loss = by_reason.get(
        STOP_LOSS_REASON,
        summarize_exit_reason(
            rows,
            STOP_LOSS_REASON,
        ),
    )

    take_profit = by_reason.get(
        TAKE_PROFIT_REASON,
        summarize_exit_reason(
            rows,
            TAKE_PROFIT_REASON,
        ),
    )

    avg_pnl_difference = None
    avg_pct_difference = None

    if (
        stop_loss["average_pnl_usd"]
        is not None
        and take_profit["average_pnl_usd"]
        is not None
    ):
        avg_pnl_difference = (
            take_profit["average_pnl_usd"]
            - stop_loss["average_pnl_usd"]
        )

    if (
        stop_loss["average_pnl_pct"]
        is not None
        and take_profit["average_pnl_pct"]
        is not None
    ):
        avg_pct_difference = (
            take_profit["average_pnl_pct"]
            - stop_loss["average_pnl_pct"]
        )

    known_reason_trades = sum(
        summary["trades"]
        for reason, summary in by_reason.items()
        if reason != "unknown"
    )

    unknown_reason_trades = (
        by_reason.get(
            "unknown",
            {"trades": 0},
        )["trades"]
    )

    return {
        "analysis_version":
            EXIT_ANALYSIS_VERSION,
        "rows_analyzed": len(rows),
        "exit_reasons": by_reason,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "known_reason_trades":
            known_reason_trades,
        "unknown_reason_trades":
            unknown_reason_trades,
        "take_profit_minus_stop_loss": {
            "average_pnl_usd":
                avg_pnl_difference,
            "average_pnl_pct":
                avg_pct_difference,
        },
    }
