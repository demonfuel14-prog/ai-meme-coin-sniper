"""Deterministic performance metrics for Phase 4 experiments."""

from typing import Any


EXPERIMENT_METRICS_VERSION = "experiment_metrics_v1"


def _safe_float(
    value: Any,
    default: float = 0.0,
) -> float:
    try:
        if value is None:
            return default

        return float(value)

    except (TypeError, ValueError):
        return default


def calculate_experiment_metrics(
    summary: dict[str, Any],
) -> dict[str, Any]:
    """Calculate metrics from completed paper trades only."""

    closed_trades = summary.get(
        "closed_trades",
        [],
    )

    if not isinstance(closed_trades, list):
        closed_trades = []

    pnls = [
        _safe_float(
            trade.get(
                "realized_pnl_usd",
                0.0,
            )
        )
        for trade in closed_trades
        if isinstance(trade, dict)
    ]

    winning_pnls = [
        pnl
        for pnl in pnls
        if pnl > 0.0
    ]

    losing_pnls = [
        pnl
        for pnl in pnls
        if pnl < 0.0
    ]

    breakeven_trades = sum(
        1
        for pnl in pnls
        if pnl == 0.0
    )

    trade_count = len(pnls)

    total_pnl = sum(pnls)
    gross_profit = sum(winning_pnls)
    gross_loss = abs(sum(losing_pnls))

    win_rate = (
        len(winning_pnls)
        / trade_count
        * 100.0
        if trade_count
        else 0.0
    )

    average_win = (
        gross_profit
        / len(winning_pnls)
        if winning_pnls
        else 0.0
    )

    average_loss = (
        sum(losing_pnls)
        / len(losing_pnls)
        if losing_pnls
        else 0.0
    )

    profit_factor = (
        gross_profit
        / gross_loss
        if gross_loss > 0.0
        else 0.0
    )

    cumulative_pnl = 0.0
    peak_pnl = 0.0
    max_drawdown = 0.0

    for pnl in pnls:
        cumulative_pnl += pnl

        peak_pnl = max(
            peak_pnl,
            cumulative_pnl,
        )

        drawdown = (
            peak_pnl
            - cumulative_pnl
        )

        max_drawdown = max(
            max_drawdown,
            drawdown,
        )

    return {
        "metrics_version": (
            EXPERIMENT_METRICS_VERSION
        ),
        "trade_count": trade_count,
        "winning_trades": len(winning_pnls),
        "losing_trades": len(losing_pnls),
        "breakeven_trades": breakeven_trades,
        "total_pnl_usd": total_pnl,
        "win_rate": win_rate,
        "gross_profit_usd": gross_profit,
        "gross_loss_usd": gross_loss,
        "average_win_usd": average_win,
        "average_loss_usd": average_loss,
        "profit_factor": profit_factor,
        "max_drawdown_usd": max_drawdown,
    }
    