"""Phase 24 Profitability Add-On 6.

Research-only comparison of alternative simulated exit methods.

This module never changes PaperTrader, strategy_16, production parameters,
wallet behavior, or live execution. It reads historical/repeated observations
and evaluates alternative exits with deterministic after-fee accounting.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import pstdev
from typing import Any, Iterable, Mapping

from python.execution_simulator import (
    calculate_slippage,
    get_execution_model_config,
)
from python.phase22_winrate_intelligence import (
    MARKET_STATE_PATH,
    PAPER_HISTORY_PATH,
)


VERSION = "phase24_adaptive_exit_research_v1"

STARTING_POSITION_USD = 100.0

FIXED_STOP_LOSS_PCT = 20.0
FIXED_TAKE_PROFIT_PCT = 5.0

TRAILING_STOP_PCT = 8.0

BREAKEVEN_ACTIVATION_PCT = 5.0

TIME_EXIT_MINUTES = 15.0

PARTIAL_TAKE_PROFIT_PCT = 5.0
PARTIAL_EXIT_FRACTION = 0.50
PARTIAL_TRAILING_STOP_PCT = 8.0

MAX_RESEARCH_HORIZON_MINUTES = 60.0
MIN_FUTURE_OBSERVATIONS = 2
MIN_LEADER_EPISODES = 20


VARIANT_ORDER = (
    "fixed_tp_sl",
    "trailing_stop",
    "break_even",
    "momentum_exit",
    "time_exit",
    "partial_exit",
)


VARIANT_LABELS = {
    "fixed_tp_sl": "Fixed TP / SL",
    "trailing_stop": "Trailing Stop",
    "break_even": "Break-Even",
    "momentum_exit": "Momentum Exit",
    "time_exit": "Time Exit",
    "partial_exit": "Partial Exit",
}


SAFETY = {
    "research_only": True,
    "simulation_only": True,
    "controls_production_exits": False,
    "mutates_paper_history": False,
    "production_champion_mutation_allowed": False,
    "automatic_production_promotion_allowed": False,
    "live_execution_allowed": False,
}


def _number(
    value: Any,
) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(result):
        return None

    return result


def _timestamp(
    value: Any,
) -> datetime | None:
    if isinstance(value, datetime):
        result = value
    elif isinstance(value, str):
        text = value.strip()

        if not text:
            return None

        if text.endswith("Z"):
            text = text[:-1] + "+00:00"

        try:
            result = datetime.fromisoformat(text)
        except ValueError:
            return None
    else:
        return None

    if result.tzinfo is None:
        result = result.replace(
            tzinfo=timezone.utc
        )

    return result.astimezone(
        timezone.utc
    )


def _observation_time(
    row: Mapping[str, Any],
) -> datetime | None:
    for key in (
        "observed_at",
        "timestamp",
        "collected_at",
        "scanned_at",
        "created_at",
    ):
        result = _timestamp(
            row.get(key)
        )

        if result is not None:
            return result

    return None


def _price(
    row: Mapping[str, Any],
) -> float | None:
    for key in (
        "price",
        "price_usd",
        "market_price",
        "current_price",
        "entry_reference_price",
    ):
        value = _number(
            row.get(key)
        )

        if value is not None and value > 0:
            return value

    return None


def _liquidity(
    row: Mapping[str, Any],
) -> float | None:
    for key in (
        "liquidity_usd",
        "liquidity",
    ):
        value = _number(
            row.get(key)
        )

        if value is not None and value > 0:
            return value

    return None


def _features(
    row: Mapping[str, Any],
) -> Mapping[str, Any]:
    for key in (
        "phase22_features",
        "features",
        "phase22_features_at_entry",
    ):
        value = row.get(key)

        if isinstance(value, Mapping):
            return value

    return row


def _m5_momentum(
    row: Mapping[str, Any],
) -> float | None:
    features = _features(row)

    return _number(
        features.get(
            "price_change_m5_pct"
        )
    )


def _observation_list(
    payload: Any,
) -> list[Mapping[str, Any]]:
    if isinstance(payload, list):
        return [
            item
            for item in payload
            if isinstance(item, Mapping)
        ]

    if not isinstance(payload, Mapping):
        return []

    for key in (
        "observations",
        "snapshots",
        "history",
    ):
        value = payload.get(key)

        if isinstance(value, list):
            return [
                item
                for item in value
                if isinstance(item, Mapping)
            ]

    if _price(payload) is not None:
        return [payload]

    return []


def _load_json(
    path: str | Path,
    default: Any,
) -> Any:
    try:
        return json.loads(
            Path(path).read_text(
                encoding="utf-8-sig"
            )
        )
    except (
        OSError,
        json.JSONDecodeError,
    ):
        return default


def _market_trajectories(
    state: Mapping[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    tokens = state.get(
        "tokens",
        {},
    )

    grouped: dict[
        str,
        list[dict[str, Any]],
    ] = {}

    if isinstance(tokens, Mapping):
        iterable = tokens.items()

        for address, payload in iterable:
            rows = _observation_list(
                payload
            )

            normalized = []

            for row in rows:
                price = _price(row)
                when = _observation_time(row)

                if (
                    price is None
                    or when is None
                ):
                    continue

                normalized.append(
                    {
                        "address": str(
                            row.get("address")
                            or address
                        ),
                        "symbol": (
                            row.get("symbol")
                            or str(address)
                        ),
                        "timestamp": when,
                        "price": price,
                        "liquidity_usd": (
                            _liquidity(row)
                        ),
                        "price_change_m5_pct": (
                            _m5_momentum(row)
                        ),
                    }
                )

            if normalized:
                normalized.sort(
                    key=lambda item: (
                        item["timestamp"]
                    )
                )

                grouped[
                    str(address)
                ] = normalized

    elif isinstance(tokens, list):
        for row in tokens:
            if not isinstance(
                row,
                Mapping,
            ):
                continue

            address = row.get(
                "address"
            )

            price = _price(row)
            when = _observation_time(row)

            if (
                not address
                or price is None
                or when is None
            ):
                continue

            grouped.setdefault(
                str(address),
                [],
            ).append(
                {
                    "address": str(address),
                    "symbol": (
                        row.get("symbol")
                        or str(address)
                    ),
                    "timestamp": when,
                    "price": price,
                    "liquidity_usd": (
                        _liquidity(row)
                    ),
                    "price_change_m5_pct": (
                        _m5_momentum(row)
                    ),
                }
            )

        for rows in grouped.values():
            rows.sort(
                key=lambda item: (
                    item["timestamp"]
                )
            )

    return grouped


def _closed_trades(
    payload: Any,
) -> list[dict[str, Any]]:
    if isinstance(payload, Mapping):
        rows = payload.get(
            "closed_trades",
            [],
        )
    elif isinstance(payload, list):
        rows = payload
    else:
        return []

    return [
        dict(item)
        for item in rows
        if (
            isinstance(item, Mapping)
            and str(
                item.get(
                    "status",
                    "closed",
                )
            ).lower()
            == "closed"
        )
    ]


def build_exit_episodes(
    market_state: Mapping[str, Any],
    paper_payload: Any,
) -> list[dict[str, Any]]:
    trajectories = _market_trajectories(
        market_state
    )

    trades = _closed_trades(
        paper_payload
    )

    episodes = []

    for trade_index, trade in enumerate(
        trades
    ):
        address = trade.get(
            "address"
        )

        opened_at = _timestamp(
            trade.get(
                "opened_at"
            )
        )

        if (
            not address
            or opened_at is None
        ):
            continue

        history = trajectories.get(
            str(address),
            [],
        )

        entry_market_price = _number(
            trade.get(
                "market_price_at_signal"
            )
        )

        if (
            entry_market_price is None
            or entry_market_price <= 0
        ):
            entry_market_price = _number(
                trade.get(
                    "entry_price"
                )
            )

        if (
            entry_market_price is None
            or entry_market_price <= 0
        ):
            continue

        entry_liquidity = _number(
            trade.get(
                "liquidity_at_entry"
            )
        )

        entry_features = trade.get(
            "phase22_features_at_entry"
        )

        entry_momentum = None

        if isinstance(
            entry_features,
            Mapping,
        ):
            entry_momentum = _number(
                entry_features.get(
                    "price_change_m5_pct"
                )
            )

        end_time = (
            opened_at
            + timedelta(
                minutes=MAX_RESEARCH_HORIZON_MINUTES
            )
        )

        future = [
            row
            for row in history
            if (
                row["timestamp"] > opened_at
                and row["timestamp"] <= end_time
            )
        ]

        if len(future) < MIN_FUTURE_OBSERVATIONS:
            continue

        path = [
            {
                "timestamp": opened_at,
                "price": entry_market_price,
                "liquidity_usd": entry_liquidity,
                "price_change_m5_pct": (
                    entry_momentum
                ),
            }
        ]

        path.extend(
            future
        )

        episodes.append(
            {
                "episode_id": (
                    f"{trade_index}:"
                    f"{address}:"
                    f"{opened_at.isoformat()}"
                ),
                "address": str(address),
                "symbol": (
                    trade.get("symbol")
                    or str(address)
                ),
                "strategy_version": (
                    trade.get(
                        "strategy_version"
                    )
                    or "unknown"
                ),
                "opened_at": (
                    opened_at.isoformat()
                ),
                "path": path,
            }
        )

    return episodes


def _execution_config() -> dict[str, Any]:
    return dict(
        get_execution_model_config()
    )


def _slippage(
    requested_usd: float,
    liquidity_usd: float | None,
) -> float:
    if requested_usd <= 0:
        return 0.0

    try:
        return float(
            calculate_slippage(
                requested_usd,
                liquidity_usd,
            )
        )
    except (TypeError, ValueError):
        return float(
            calculate_slippage(
                requested_usd,
                None,
            )
        )


def _entry_fill(
    row: Mapping[str, Any],
    *,
    position_usd: float,
) -> dict[str, float]:
    config = _execution_config()

    market_price = float(
        row["price"]
    )

    liquidity = _number(
        row.get(
            "liquidity_usd"
        )
    )

    slippage = _slippage(
        position_usd,
        liquidity,
    )

    execution_price = (
        market_price
        * (1.0 + slippage)
    )

    quantity = (
        position_usd
        / execution_price
    )

    trading_fee = (
        position_usd
        * float(
            config[
                "default_trading_fee_pct"
            ]
        )
    )

    network_fee = float(
        config[
            "default_network_fee_usd"
        ]
    )

    fees = (
        trading_fee
        + network_fee
    )

    return {
        "market_price": market_price,
        "execution_price": execution_price,
        "quantity": quantity,
        "entry_fees_usd": fees,
        "initial_cost_basis_usd": (
            position_usd
            + fees
        ),
        "slippage_pct": slippage,
    }


def _sell_fill(
    *,
    quantity: float,
    row: Mapping[str, Any],
) -> dict[str, float]:
    config = _execution_config()

    market_price = float(
        row["price"]
    )

    liquidity = _number(
        row.get(
            "liquidity_usd"
        )
    )

    requested_market_value = (
        quantity
        * market_price
    )

    slippage = _slippage(
        requested_market_value,
        liquidity,
    )

    execution_price = (
        market_price
        * (1.0 - slippage)
    )

    gross = (
        quantity
        * execution_price
    )

    trading_fee = (
        gross
        * float(
            config[
                "default_trading_fee_pct"
            ]
        )
    )

    network_fee = float(
        config[
            "default_network_fee_usd"
        ]
    )

    fees = (
        trading_fee
        + network_fee
    )

    return {
        "market_price": market_price,
        "execution_price": execution_price,
        "gross_usd": gross,
        "fees_usd": fees,
        "net_proceeds_usd": (
            gross
            - fees
        ),
        "slippage_pct": slippage,
    }


def _return_pct(
    current_price: float,
    entry_execution_price: float,
) -> float:
    return (
        (
            current_price
            / entry_execution_price
        )
        - 1.0
    ) * 100.0


def _final_result(
    *,
    variant: str,
    entry: Mapping[str, float],
    proceeds: float,
    exit_fees: float,
    reason: str,
    exit_row: Mapping[str, Any],
    partial_exit_count: int = 0,
) -> dict[str, Any]:
    cost_basis = float(
        entry[
            "initial_cost_basis_usd"
        ]
    )

    pnl = (
        proceeds
        - cost_basis
    )

    return {
        "variant": variant,
        "label": (
            VARIANT_LABELS[
                variant
            ]
        ),
        "exit_reason": reason,
        "exit_timestamp": (
            exit_row[
                "timestamp"
            ].isoformat()
        ),
        "exit_market_price": float(
            exit_row["price"]
        ),
        "entry_execution_price": float(
            entry[
                "execution_price"
            ]
        ),
        "initial_cost_basis_usd": (
            cost_basis
        ),
        "net_proceeds_usd": (
            proceeds
        ),
        "after_fee_pnl_usd": pnl,
        "after_fee_return_pct": (
            pnl
            / cost_basis
            * 100.0
        ),
        "entry_fees_usd": float(
            entry[
                "entry_fees_usd"
            ]
        ),
        "exit_fees_usd": exit_fees,
        "total_fees_usd": (
            float(
                entry[
                    "entry_fees_usd"
                ]
            )
            + exit_fees
        ),
        "partial_exit_count": (
            partial_exit_count
        ),
    }


def _close_all(
    *,
    variant: str,
    entry: Mapping[str, float],
    quantity: float,
    row: Mapping[str, Any],
    reason: str,
) -> dict[str, Any]:
    sell = _sell_fill(
        quantity=quantity,
        row=row,
    )

    return _final_result(
        variant=variant,
        entry=entry,
        proceeds=float(
            sell[
                "net_proceeds_usd"
            ]
        ),
        exit_fees=float(
            sell[
                "fees_usd"
            ]
        ),
        reason=reason,
        exit_row=row,
    )


def simulate_fixed_tp_sl(
    path: list[Mapping[str, Any]],
) -> dict[str, Any]:
    variant = "fixed_tp_sl"

    entry = _entry_fill(
        path[0],
        position_usd=(
            STARTING_POSITION_USD
        ),
    )

    quantity = float(
        entry["quantity"]
    )

    for row in path[1:]:
        move = _return_pct(
            float(row["price"]),
            float(
                entry[
                    "execution_price"
                ]
            ),
        )

        if move <= -FIXED_STOP_LOSS_PCT:
            return _close_all(
                variant=variant,
                entry=entry,
                quantity=quantity,
                row=row,
                reason="fixed_stop_loss",
            )

        if move >= FIXED_TAKE_PROFIT_PCT:
            return _close_all(
                variant=variant,
                entry=entry,
                quantity=quantity,
                row=row,
                reason="fixed_take_profit",
            )

    return _close_all(
        variant=variant,
        entry=entry,
        quantity=quantity,
        row=path[-1],
        reason="research_horizon",
    )


def simulate_trailing_stop(
    path: list[Mapping[str, Any]],
) -> dict[str, Any]:
    variant = "trailing_stop"

    entry = _entry_fill(
        path[0],
        position_usd=(
            STARTING_POSITION_USD
        ),
    )

    quantity = float(
        entry["quantity"]
    )

    entry_price = float(
        entry["execution_price"]
    )

    peak = entry_price

    for row in path[1:]:
        price = float(
            row["price"]
        )

        peak = max(
            peak,
            price,
        )

        move = _return_pct(
            price,
            entry_price,
        )

        if move <= -FIXED_STOP_LOSS_PCT:
            return _close_all(
                variant=variant,
                entry=entry,
                quantity=quantity,
                row=row,
                reason="hard_stop_loss",
            )

        if (
            peak > entry_price
            and price
            <= peak
            * (
                1.0
                - TRAILING_STOP_PCT
                / 100.0
            )
        ):
            return _close_all(
                variant=variant,
                entry=entry,
                quantity=quantity,
                row=row,
                reason="trailing_stop",
            )

    return _close_all(
        variant=variant,
        entry=entry,
        quantity=quantity,
        row=path[-1],
        reason="research_horizon",
    )


def simulate_break_even(
    path: list[Mapping[str, Any]],
) -> dict[str, Any]:
    variant = "break_even"

    entry = _entry_fill(
        path[0],
        position_usd=(
            STARTING_POSITION_USD
        ),
    )

    quantity = float(
        entry["quantity"]
    )

    entry_price = float(
        entry["execution_price"]
    )

    activated = False

    for row in path[1:]:
        price = float(
            row["price"]
        )

        move = _return_pct(
            price,
            entry_price,
        )

        if move <= -FIXED_STOP_LOSS_PCT:
            return _close_all(
                variant=variant,
                entry=entry,
                quantity=quantity,
                row=row,
                reason="hard_stop_loss",
            )

        if (
            move
            >= BREAKEVEN_ACTIVATION_PCT
        ):
            activated = True

        if (
            activated
            and price <= entry_price
        ):
            return _close_all(
                variant=variant,
                entry=entry,
                quantity=quantity,
                row=row,
                reason="break_even_stop",
            )

    return _close_all(
        variant=variant,
        entry=entry,
        quantity=quantity,
        row=path[-1],
        reason="research_horizon",
    )


def simulate_momentum_exit(
    path: list[Mapping[str, Any]],
) -> dict[str, Any]:
    variant = "momentum_exit"

    entry = _entry_fill(
        path[0],
        position_usd=(
            STARTING_POSITION_USD
        ),
    )

    quantity = float(
        entry["quantity"]
    )

    entry_price = float(
        entry["execution_price"]
    )

    previous_price = float(
        path[0]["price"]
    )

    negative_streak = 0

    for row in path[1:]:
        price = float(
            row["price"]
        )

        move = _return_pct(
            price,
            entry_price,
        )

        if move <= -FIXED_STOP_LOSS_PCT:
            return _close_all(
                variant=variant,
                entry=entry,
                quantity=quantity,
                row=row,
                reason="hard_stop_loss",
            )

        step_negative = (
            price < previous_price
        )

        m5 = _number(
            row.get(
                "price_change_m5_pct"
            )
        )

        momentum_negative = (
            m5 is not None
            and m5 <= -5.0
        )

        if (
            step_negative
            or momentum_negative
        ):
            negative_streak += 1
        else:
            negative_streak = 0

        if negative_streak >= 2:
            return _close_all(
                variant=variant,
                entry=entry,
                quantity=quantity,
                row=row,
                reason="momentum_deterioration",
            )

        previous_price = price

    return _close_all(
        variant=variant,
        entry=entry,
        quantity=quantity,
        row=path[-1],
        reason="research_horizon",
    )


def simulate_time_exit(
    path: list[Mapping[str, Any]],
) -> dict[str, Any]:
    variant = "time_exit"

    entry = _entry_fill(
        path[0],
        position_usd=(
            STARTING_POSITION_USD
        ),
    )

    quantity = float(
        entry["quantity"]
    )

    entry_price = float(
        entry["execution_price"]
    )

    started = path[0][
        "timestamp"
    ]

    for row in path[1:]:
        price = float(
            row["price"]
        )

        move = _return_pct(
            price,
            entry_price,
        )

        if move <= -FIXED_STOP_LOSS_PCT:
            return _close_all(
                variant=variant,
                entry=entry,
                quantity=quantity,
                row=row,
                reason="hard_stop_loss",
            )

        elapsed = (
            row["timestamp"]
            - started
        ).total_seconds() / 60.0

        if elapsed >= TIME_EXIT_MINUTES:
            return _close_all(
                variant=variant,
                entry=entry,
                quantity=quantity,
                row=row,
                reason="time_exit",
            )

    return _close_all(
        variant=variant,
        entry=entry,
        quantity=quantity,
        row=path[-1],
        reason="research_horizon",
    )


def simulate_partial_exit(
    path: list[Mapping[str, Any]],
) -> dict[str, Any]:
    variant = "partial_exit"

    entry = _entry_fill(
        path[0],
        position_usd=(
            STARTING_POSITION_USD
        ),
    )

    initial_quantity = float(
        entry["quantity"]
    )

    remaining_quantity = (
        initial_quantity
    )

    entry_price = float(
        entry["execution_price"]
    )

    proceeds = 0.0
    exit_fees = 0.0
    partial_count = 0
    partial_taken = False
    peak = entry_price

    for row in path[1:]:
        price = float(
            row["price"]
        )

        peak = max(
            peak,
            price,
        )

        move = _return_pct(
            price,
            entry_price,
        )

        if (
            not partial_taken
            and move
            >= PARTIAL_TAKE_PROFIT_PCT
        ):
            sell_quantity = (
                initial_quantity
                * PARTIAL_EXIT_FRACTION
            )

            sell_quantity = min(
                sell_quantity,
                remaining_quantity,
            )

            sell = _sell_fill(
                quantity=sell_quantity,
                row=row,
            )

            proceeds += float(
                sell[
                    "net_proceeds_usd"
                ]
            )

            exit_fees += float(
                sell[
                    "fees_usd"
                ]
            )

            remaining_quantity -= (
                sell_quantity
            )

            partial_taken = True
            partial_count += 1

            if remaining_quantity <= 0:
                return _final_result(
                    variant=variant,
                    entry=entry,
                    proceeds=proceeds,
                    exit_fees=exit_fees,
                    reason=(
                        "partial_take_profit"
                    ),
                    exit_row=row,
                    partial_exit_count=(
                        partial_count
                    ),
                )

            continue

        if (
            not partial_taken
            and move
            <= -FIXED_STOP_LOSS_PCT
        ):
            sell = _sell_fill(
                quantity=(
                    remaining_quantity
                ),
                row=row,
            )

            proceeds += float(
                sell[
                    "net_proceeds_usd"
                ]
            )

            exit_fees += float(
                sell[
                    "fees_usd"
                ]
            )

            return _final_result(
                variant=variant,
                entry=entry,
                proceeds=proceeds,
                exit_fees=exit_fees,
                reason="hard_stop_loss",
                exit_row=row,
                partial_exit_count=(
                    partial_count
                ),
            )

        if partial_taken:
            break_even_hit = (
                price <= entry_price
            )

            trailing_hit = (
                price
                <= peak
                * (
                    1.0
                    - PARTIAL_TRAILING_STOP_PCT
                    / 100.0
                )
            )

            if (
                break_even_hit
                or trailing_hit
            ):
                sell = _sell_fill(
                    quantity=(
                        remaining_quantity
                    ),
                    row=row,
                )

                proceeds += float(
                    sell[
                        "net_proceeds_usd"
                    ]
                )

                exit_fees += float(
                    sell[
                        "fees_usd"
                    ]
                )

                return _final_result(
                    variant=variant,
                    entry=entry,
                    proceeds=proceeds,
                    exit_fees=exit_fees,
                    reason=(
                        "partial_break_even"
                        if break_even_hit
                        else "partial_trailing_stop"
                    ),
                    exit_row=row,
                    partial_exit_count=(
                        partial_count
                    ),
                )

    if remaining_quantity > 0:
        row = path[-1]

        sell = _sell_fill(
            quantity=remaining_quantity,
            row=row,
        )

        proceeds += float(
            sell[
                "net_proceeds_usd"
            ]
        )

        exit_fees += float(
            sell[
                "fees_usd"
            ]
        )

    return _final_result(
        variant=variant,
        entry=entry,
        proceeds=proceeds,
        exit_fees=exit_fees,
        reason="research_horizon",
        exit_row=path[-1],
        partial_exit_count=(
            partial_count
        ),
    )


SIMULATORS = {
    "fixed_tp_sl": (
        simulate_fixed_tp_sl
    ),
    "trailing_stop": (
        simulate_trailing_stop
    ),
    "break_even": (
        simulate_break_even
    ),
    "momentum_exit": (
        simulate_momentum_exit
    ),
    "time_exit": (
        simulate_time_exit
    ),
    "partial_exit": (
        simulate_partial_exit
    ),
}


def simulate_episode(
    episode: Mapping[str, Any],
) -> dict[str, Any]:
    path = list(
        episode.get(
            "path",
            []
        )
    )

    if len(path) < 2:
        raise ValueError(
            "Exit-research episode requires "
            "at least two observations."
        )

    variants = {}

    for name in VARIANT_ORDER:
        result = SIMULATORS[
            name
        ](
            path
        )

        variants[name] = result

    return {
        "episode_id": (
            episode.get(
                "episode_id"
            )
        ),
        "address": (
            episode.get(
                "address"
            )
        ),
        "symbol": (
            episode.get(
                "symbol"
            )
        ),
        "strategy_version": (
            episode.get(
                "strategy_version"
            )
        ),
        "variants": variants,
    }


def _profit_factor(
    values: Iterable[float],
) -> float | None:
    values = list(values)

    gross_profit = sum(
        value
        for value in values
        if value > 0
    )

    gross_loss = abs(
        sum(
            value
            for value in values
            if value < 0
        )
    )

    if gross_loss <= 0:
        if gross_profit > 0:
            return None

        return 0.0

    return (
        gross_profit
        / gross_loss
    )


def _max_drawdown(
    values: Iterable[float],
) -> float:
    equity = 0.0
    peak = 0.0
    max_dd = 0.0

    for value in values:
        equity += value
        peak = max(
            peak,
            equity,
        )

        drawdown = (
            peak
            - equity
        )

        max_dd = max(
            max_dd,
            drawdown,
        )

    return max_dd


def summarize_results(
    episode_results: Iterable[
        Mapping[str, Any]
    ],
) -> list[dict[str, Any]]:
    episode_results = list(
        episode_results
    )

    summaries = []

    for name in VARIANT_ORDER:
        rows = []

        for episode in episode_results:
            variants = episode.get(
                "variants",
                {},
            )

            row = variants.get(
                name
            )

            if isinstance(
                row,
                Mapping,
            ):
                rows.append(
                    row
                )

        pnl = [
            float(
                row[
                    "after_fee_pnl_usd"
                ]
            )
            for row in rows
        ]

        fees = sum(
            float(
                row[
                    "total_fees_usd"
                ]
            )
            for row in rows
        )

        wins = sum(
            value > 0
            for value in pnl
        )

        losses = sum(
            value < 0
            for value in pnl
        )

        flats = sum(
            value == 0
            for value in pnl
        )

        total = sum(pnl)

        summaries.append(
            {
                "variant": name,
                "label": (
                    VARIANT_LABELS[
                        name
                    ]
                ),
                "episodes": len(rows),
                "wins": wins,
                "losses": losses,
                "flats": flats,
                "win_rate_pct": (
                    wins
                    / len(pnl)
                    * 100.0
                    if pnl
                    else None
                ),
                "total_after_fee_pnl_usd": (
                    total
                ),
                "after_fee_expectancy_usd": (
                    total
                    / len(pnl)
                    if pnl
                    else None
                ),
                "profit_factor": (
                    _profit_factor(
                        pnl
                    )
                    if pnl
                    else None
                ),
                "max_drawdown_usd": (
                    _max_drawdown(
                        pnl
                    )
                    if pnl
                    else 0.0
                ),
                "pnl_stdev_usd": (
                    pstdev(pnl)
                    if len(pnl) >= 2
                    else (
                        0.0
                        if pnl
                        else None
                    )
                ),
                "total_fees_usd": fees,
            }
        )

    return summaries


def _research_leaders(
    summaries: Iterable[
        Mapping[str, Any]
    ],
) -> tuple[
    dict[str, Any] | None,
    dict[str, Any] | None,
]:
    summaries = [
        dict(item)
        for item in summaries
        if (
            item.get(
                "episodes",
                0,
            )
            > 0
            and item.get(
                "after_fee_expectancy_usd"
            )
            is not None
        )
    ]

    if not summaries:
        return None, None

    ranked = sorted(
        summaries,
        key=lambda item: (
            -float(
                item[
                    "after_fee_expectancy_usd"
                ]
            ),
            float(
                item[
                    "max_drawdown_usd"
                ]
            ),
            -float(
                item.get(
                    "profit_factor"
                )
                or 0.0
            ),
            str(
                item[
                    "variant"
                ]
            ),
        ),
    )

    provisional = dict(
        ranked[0]
    )

    eligible = [
        item
        for item in ranked
        if int(
            item.get(
                "episodes",
                0,
            )
        )
        >= MIN_LEADER_EPISODES
    ]

    validated = (
        dict(eligible[0])
        if eligible
        else None
    )

    return provisional, validated


def status(
    *,
    market_state: Mapping[str, Any] | None = None,
    paper_payload: Any = None,
) -> dict[str, Any]:
    if market_state is None:
        market_state = _load_json(
            MARKET_STATE_PATH,
            {},
        )

    if paper_payload is None:
        paper_payload = _load_json(
            PAPER_HISTORY_PATH,
            {},
        )

    if not isinstance(
        market_state,
        Mapping,
    ):
        market_state = {}

    episodes = build_exit_episodes(
        market_state,
        paper_payload,
    )

    results = [
        simulate_episode(
            episode
        )
        for episode in episodes
    ]

    summaries = summarize_results(
        results
    )

    (
        provisional,
        validated,
    ) = _research_leaders(
        summaries
    )

    execution_model = (
        _execution_config()
    )

    return {
        "version": VERSION,
        **SAFETY,
        "status": (
            "ready"
            if episodes
            else "collecting"
        ),
        "baseline": {
            "strategy_version": (
                "strategy_16"
            ),
            "variant": (
                "fixed_tp_sl"
            ),
            "stop_loss_pct": (
                FIXED_STOP_LOSS_PCT
            ),
            "take_profit_pct": (
                FIXED_TAKE_PROFIT_PCT
            ),
        },
        "variants": [
            {
                "variant": name,
                "label": (
                    VARIANT_LABELS[
                        name
                    ]
                ),
            }
            for name in VARIANT_ORDER
        ],
        "eligible_episodes": len(
            episodes
        ),
        "minimum_future_observations": (
            MIN_FUTURE_OBSERVATIONS
        ),
        "maximum_research_horizon_minutes": (
            MAX_RESEARCH_HORIZON_MINUTES
        ),
        "minimum_leader_episodes": (
            MIN_LEADER_EPISODES
        ),
        "execution_model": (
            execution_model
        ),
        "comparison": summaries,
        "provisional_research_leader": (
            provisional
        ),
        "validated_research_leader": (
            validated
        ),
        "leader_validation_status": (
            "SUFFICIENT_RESEARCH_SAMPLE"
            if validated is not None
            else "INSUFFICIENT_RESEARCH_SAMPLE"
        ),
        "methodology": {
            "entry_population": (
                "existing closed paper-trade entries "
                "matched to subsequent repeated market observations"
            ),
            "future_leakage_policy": (
                "exit decisions consume observations sequentially "
                "after the recorded entry time"
            ),
            "accounting": (
                "deterministic after-fee research accounting "
                "using execution_v1 fee/slippage configuration"
            ),
            "production_effect": (
                "none"
            ),
        },
    }
