from __future__ import annotations

from typing import Any

ACCOUNTING_CONSISTENCY_VERSION = "dashboard_accounting_consistency_v1"


def normalize_win_rate_percent(value: Any) -> float:
    number = float(value or 0.0)
    if number < 0:
        raise ValueError("win rate cannot be negative")
    if number <= 1.0:
        number *= 100.0
    if number > 100.0:
        raise ValueError("win rate cannot exceed 100 percent")
    return number


def reconcile_portfolio_summary(summary: dict[str, Any], *, tolerance: float = 0.02) -> dict[str, Any]:
    starting = float(summary.get("starting_balance", 0.0))
    cash = float(summary.get("virtual_balance", summary.get("virtual_cash", 0.0)))
    open_value = float(summary.get("open_value", summary.get("open_position_value", 0.0)))
    portfolio = float(summary.get("portfolio_value", cash + open_value))
    total_pnl = float(summary.get("total_pnl", summary.get("total_pnl_usd", portfolio - starting)))
    portfolio_gap = portfolio - (cash + open_value)
    pnl_gap = total_pnl - (portfolio - starting)
    return {
        "version": ACCOUNTING_CONSISTENCY_VERSION,
        "consistent": abs(portfolio_gap) <= tolerance and abs(pnl_gap) <= tolerance,
        "portfolio_gap_usd": round(portfolio_gap, 6),
        "total_pnl_gap_usd": round(pnl_gap, 6),
    }