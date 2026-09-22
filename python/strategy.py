# Strategy 8 - experimental paper-trading strategy
# Built from Strategy 7 simulation analysis

"""Shared scanner scoring and simulation exit rules."""

from __future__ import annotations

from typing import Any


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def calculate_score(
    liquidity_usd: Any,
    volume_24h_usd: Any,
    buys_24h: Any,
    sells_24h: Any,
) -> int:
    """Return the 80-point scanner score."""

    liquidity = _as_float(liquidity_usd)
    volume = _as_float(volume_24h_usd)
    transactions = _as_int(buys_24h) + _as_int(sells_24h)
    buys = _as_int(buys_24h)
    sells = _as_int(sells_24h)
    score = 0


    if 15_000 <= liquidity < 25_000:
        score += 30
    elif liquidity >= 10_000:
        score += 15

    if volume >= 50_000:
        score += 30
    elif volume >= 10_000:
        score += 15

    if transactions >= 250:
        score += 20
    elif transactions >= 50:
        score += 10

    if sells > 0 and buys < sells * 1.10:
        return 0

    if sells > 0:
        buy_sell_ratio = buys / sells
        if 1.20 <= buy_sell_ratio < 1.30:
            score += 10

    return score


def exit_reason(
    entry_price: float,
    current_price: float,
    stop_loss_pct: float,
    take_profit_pct: float,
) -> str | None:
    """Apply the same close conditions used by paper trading."""

    stop_price = entry_price * (1 - stop_loss_pct / 100)
    target_price = entry_price * (1 + take_profit_pct / 100)

    if current_price <= stop_price:
        return "simulated stop-loss"

    if current_price >= target_price:
        return "simulated take-profit"

    return None