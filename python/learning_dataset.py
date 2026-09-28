from __future__ import annotations

from typing import Any


DATASET_SCHEMA_VERSION = "learning_dataset_v1"

CORE_FEATURES = (
    "score",
    "liquidity_at_entry",
    "market_price_at_signal",
    "entry_price",
    "entry_slippage_pct",
    "entry_latency_ms",
    "entry_fees_usd",
    "entry_partial_fill",
)

OPTIONAL_MARKET_FEATURES = (
    "volume_at_entry",
    "volume_24h_at_entry",
    "buys_at_entry",
    "sells_at_entry",
    "transactions_at_entry",
    "buy_sell_ratio_at_entry",
    "momentum_at_entry",
    "token_age_at_entry",
)

EXECUTION_OUTCOME_FEATURES = (
    "exit_price",
    "exit_slippage_pct",
    "exit_latency_ms",
    "exit_fees_usd",
    "exit_partial_fill",
)

LABEL_FIELDS = (
    "realized_pnl_usd",
    "realized_pnl_pct",
    "exit_reason",
)


def _available(value: Any) -> bool:
    return value is not None


def _number(value: Any) -> float | None:
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _initial_cost_basis_usd(
    trade: dict[str, Any],
) -> float | None:
    stored_basis = _number(
        trade.get("initial_cost_basis_usd")
    )

    if stored_basis is not None and stored_basis > 0:
        return stored_basis

    entry_filled_usd = _number(
        trade.get("entry_filled_usd")
    )
    entry_fees_usd = _number(
        trade.get("entry_fees_usd")
    )

    if entry_filled_usd is not None:
        reconstructed_basis = (
            entry_filled_usd
            + (entry_fees_usd or 0.0)
        )

        if reconstructed_basis > 0:
            return reconstructed_basis

    return None


def _normalized_realized_pnl_pct(
    trade: dict[str, Any],
) -> float | None:
    realized_pnl_usd = _number(
        trade.get("realized_pnl_usd")
    )
    initial_cost_basis_usd = (
        _initial_cost_basis_usd(trade)
    )

    if (
        realized_pnl_usd is not None
        and initial_cost_basis_usd is not None
        and initial_cost_basis_usd > 0
    ):
        return (
            realized_pnl_usd
            / initial_cost_basis_usd
            * 100.0
        )

    return _number(
        trade.get("realized_pnl_pct")
    )


def _outcome(realized_pnl_usd: Any) -> str:
    try:
        pnl = float(realized_pnl_usd)
    except (TypeError, ValueError):
        return "unknown"

    if pnl > 0:
        return "win"
    if pnl < 0:
        return "loss"
    return "breakeven"


def build_learning_row(trade: dict[str, Any]) -> dict[str, Any]:
    features = {
        field: trade.get(field)
        for field in CORE_FEATURES + OPTIONAL_MARKET_FEATURES
    }

    execution_outcome = {
        field: trade.get(field)
        for field in EXECUTION_OUTCOME_FEATURES
    }

    labels = {
        field: trade.get(field)
        for field in LABEL_FIELDS
    }

    labels["realized_pnl_pct"] = (
        _normalized_realized_pnl_pct(trade)
    )

    labels["outcome"] = _outcome(
        trade.get("realized_pnl_usd")
    )

    availability = {
        field: _available(features[field])
        for field in features
    }

    return {
        "schema_version": DATASET_SCHEMA_VERSION,
        "trade_id": trade.get("entry_execution_id"),
        "address": trade.get("address"),
        "symbol": trade.get("symbol"),
        "strategy_version": trade.get("strategy_version"),
        "opened_at": trade.get("opened_at"),
        "closed_at": trade.get("closed_at"),
        "features": features,
        "execution_outcome": execution_outcome,
        "labels": labels,
        "feature_availability": availability,
    }


def build_learning_dataset(
    closed_trades: list[dict[str, Any]],
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    skipped_non_closed = 0
    duplicate_trade_ids = 0
    seen_trade_ids: set[str] = set()

    for trade in closed_trades:
        if trade.get("status") != "closed":
            skipped_non_closed += 1
            continue

        row = build_learning_row(trade)
        trade_id = row.get("trade_id")

        if trade_id:
            trade_id = str(trade_id)

            if trade_id in seen_trade_ids:
                duplicate_trade_ids += 1
                continue

            seen_trade_ids.add(trade_id)

        rows.append(row)

    feature_coverage = {}

    for field in CORE_FEATURES + OPTIONAL_MARKET_FEATURES:
        available_count = sum(
            1
            for row in rows
            if row["feature_availability"][field]
        )

        feature_coverage[field] = {
            "available": available_count,
            "missing": len(rows) - available_count,
            "coverage_pct": (
                available_count / len(rows) * 100.0
                if rows
                else 0.0
            ),
        }

    return {
        "schema_version": DATASET_SCHEMA_VERSION,
        "rows": rows,
        "metadata": {
            "input_trades": len(closed_trades),
            "usable_rows": len(rows),
            "skipped_non_closed": skipped_non_closed,
            "duplicate_trade_ids": duplicate_trade_ids,
            "feature_coverage": feature_coverage,
        },
    }
