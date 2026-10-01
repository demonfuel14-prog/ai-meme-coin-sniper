from __future__ import annotations

import json
import math

from datetime import (
    datetime,
    timezone,
)
from pathlib import Path
from typing import Any


from python.liquidity_quality_intelligence import (
    status as liquidity_status,
)
from python.multi_timeframe_momentum import (
    status as momentum_status,
)
from python.phase22_winrate_intelligence import (
    MARKET_STATE_PATH,
)
from python.strategy import calculate_score


VERSION = (
    "phase24_entry_confirmation_engine_v1"
)

BASE_SCORE_THRESHOLD = 60
MIN_CONFIRMATIONS_TO_ENTER = 3


def contract() -> dict[str, Any]:
    return {
        "version": VERSION,
        "simulation_only": True,
        "research_only": True,
        "shadow_decision_only": True,
        "controls_entries": False,
        "production_champion_mutation_allowed": False,
        "automatic_production_promotion_allowed": False,
        "live_execution_allowed": False,
        "base_score_threshold": (
            BASE_SCORE_THRESHOLD
        ),
        "minimum_confirmations_to_enter": (
            MIN_CONFIRMATIONS_TO_ENTER
        ),
        "decision_states": [
            "ENTER",
            "WAIT",
            "REJECT",
        ],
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


def _parse_time(
    value: Any,
) -> datetime | None:
    if isinstance(
        value,
        datetime,
    ):
        if value.tzinfo is None:
            return value.replace(
                tzinfo=timezone.utc
            )

        return value

    if not value:
        return None

    try:
        result = datetime.fromisoformat(
            str(value)
            .strip()
            .replace(
                "Z",
                "+00:00",
            )
        )

        if result.tzinfo is None:
            result = result.replace(
                tzinfo=timezone.utc
            )

        return result

    except (TypeError, ValueError):
        return None


def _frame(
    momentum: dict[str, Any],
    name: str,
) -> dict[str, Any]:
    frames = (
        momentum.get("timeframes")
        or {}
    )

    value = (
        frames.get(name)
        or {}
    )

    if not isinstance(
        value,
        dict,
    ):
        return {}

    return value


def _frame_available(
    frame: dict[str, Any],
) -> bool:
    return bool(
        frame
        and frame.get(
            "available",
            True,
        )
        and (
            frame.get(
                "price_change_pct"
            )
            is not None
            or frame.get(
                "buy_pressure_pct"
            )
            is not None
            or frame.get(
                "direction"
            )
            is not None
        )
    )


def _positive_price(
    frame: dict[str, Any],
    minimum: float,
) -> bool:
    value = _number(
        frame.get(
            "price_change_pct"
        )
    )

    return bool(
        value is not None
        and value >= minimum
    )


def _buy_pressure(
    frame: dict[str, Any],
) -> float | None:
    return _number(
        frame.get(
            "buy_pressure_pct"
        )
    )


def _direction(
    frame: dict[str, Any],
) -> str:
    return str(
        frame.get(
            "direction",
            "",
        )
        or ""
    ).upper()


def evaluate_confirmation(
    *,
    address: str | None,
    symbol: str | None,
    base_score: float | int | None,
    momentum: dict[str, Any] | None,
    liquidity: dict[str, Any] | None,
) -> dict[str, Any]:

    momentum = (
        momentum
        if isinstance(
            momentum,
            dict,
        )
        else {}
    )

    liquidity = (
        liquidity
        if isinstance(
            liquidity,
            dict,
        )
        else {}
    )

    score = _number(
        base_score
    )

    f1 = _frame(
        momentum,
        "1m",
    )

    f5 = _frame(
        momentum,
        "5m",
    )

    f15 = _frame(
        momentum,
        "15m",
    )

    frames = [
        f1,
        f5,
        f15,
    ]

    available_frames = [
        frame
        for frame in frames
        if _frame_available(
            frame
        )
    ]

    breakout = bool(
        _frame_available(f1)
        and _frame_available(f5)
        and _positive_price(
            f1,
            0.50,
        )
        and _positive_price(
            f5,
            1.00,
        )
    )

    pullback_hold = bool(
        _frame_available(f1)
        and _frame_available(f5)
        and _frame_available(f15)
        and (
            _number(
                f1.get(
                    "price_change_pct"
                )
            )
            is not None
        )
        and (
            _number(
                f1.get(
                    "price_change_pct"
                )
            )
            >= -0.75
        )
        and _positive_price(
            f5,
            0.25,
        )
        and _positive_price(
            f15,
            0.0,
        )
    )

    strong_buy_frames = 0

    for frame in available_frames:
        pressure = _buy_pressure(
            frame
        )

        if (
            pressure is not None
            and pressure >= 55.0
        ):
            strong_buy_frames += 1

    continued_buying_pressure = (
        strong_buy_frames >= 2
    )

    bullish_frames = sum(
        1
        for frame in available_frames
        if _direction(
            frame
        ) == "BULLISH"
    )

    consecutive_confirmation = (
        bullish_frames >= 2
    )

    confirmations = {
        "breakout": breakout,
        "pullback_hold": (
            pullback_hold
        ),
        "continued_buying_pressure": (
            continued_buying_pressure
        ),
        "consecutive_confirmation": (
            consecutive_confirmation
        ),
    }

    confirmation_count = sum(
        1
        for value in confirmations.values()
        if value
    )

    liquidity_grade = str(
        liquidity.get(
            "grade",
            "COLLECTING",
        )
        or "COLLECTING"
    ).upper()

    deterioration = bool(
        liquidity.get(
            "sudden_deterioration",
            False,
        )
    )

    overall_direction = str(
        momentum.get(
            "direction",
            "COLLECTING",
        )
        or "COLLECTING"
    ).upper()

    overall_strength = _number(
        momentum.get(
            "strength"
        )
    )

    reasons: list[str] = []

    # --------------------------------------------------------
    # HARD REJECT CONDITIONS
    # --------------------------------------------------------

    if (
        score is not None
        and score < BASE_SCORE_THRESHOLD
    ):
        reasons.append(
            "BASE_SCORE_BELOW_THRESHOLD"
        )

        decision = "REJECT"

    elif deterioration:
        reasons.append(
            "LIQUIDITY_DETERIORATION"
        )

        decision = "REJECT"

    elif liquidity_grade in {
        "D",
        "F",
    }:
        reasons.append(
            "WEAK_LIQUIDITY_QUALITY"
        )

        decision = "REJECT"

    elif (
        overall_direction == "BEARISH"
        and overall_strength is not None
        and overall_strength >= 65.0
    ):
        reasons.append(
            "STRONG_BEARISH_MOMENTUM"
        )

        decision = "REJECT"

    # --------------------------------------------------------
    # WAIT / COLLECT CONDITIONS
    # --------------------------------------------------------

    elif score is None:
        reasons.append(
            "BASE_SCORE_UNAVAILABLE"
        )

        decision = "WAIT"

    elif liquidity_grade == "COLLECTING":
        reasons.append(
            "LIQUIDITY_EVIDENCE_COLLECTING"
        )

        decision = "WAIT"

    elif len(
        available_frames
    ) < 2:
        reasons.append(
            "MOMENTUM_EVIDENCE_COLLECTING"
        )

        decision = "WAIT"

    elif confirmation_count < (
        MIN_CONFIRMATIONS_TO_ENTER
    ):
        reasons.append(
            "INSUFFICIENT_CONFIRMATIONS"
        )

        decision = "WAIT"

    # --------------------------------------------------------
    # SHADOW ENTER
    # --------------------------------------------------------

    else:
        reasons.append(
            "CONFIRMATION_GATE_PASSED"
        )

        decision = "ENTER"

    # Base score is deliberately only one prerequisite.
    # It is never enough by itself to produce ENTER.

    if (
        score is not None
        and score >= BASE_SCORE_THRESHOLD
    ):
        reasons.append(
            "BASE_SCORE_PASSED"
        )

    if breakout:
        reasons.append(
            "BREAKOUT_CONFIRMED"
        )

    if pullback_hold:
        reasons.append(
            "PULLBACK_HOLD_CONFIRMED"
        )

    if continued_buying_pressure:
        reasons.append(
            "BUYING_PRESSURE_CONFIRMED"
        )

    if consecutive_confirmation:
        reasons.append(
            "CONSECUTIVE_CONFIRMATION"
        )

    if (
        liquidity_grade
        in {
            "A",
            "B",
            "C",
        }
        and not deterioration
    ):
        reasons.append(
            "LIQUIDITY_ACCEPTABLE"
        )

    return {
        **contract(),
        "address": address,
        "symbol": (
            symbol
            or address
            or "UNKNOWN"
        ),
        "decision": decision,
        "base_score": score,
        "base_score_passed": bool(
            score is not None
            and score >= BASE_SCORE_THRESHOLD
        ),
        "confirmation_count": (
            confirmation_count
        ),
        "confirmations": confirmations,
        "momentum_direction": (
            overall_direction
        ),
        "momentum_strength": (
            overall_strength
        ),
        "available_timeframes": len(
            available_frames
        ),
        "liquidity_grade": (
            liquidity_grade
        ),
        "liquidity_quality_score": (
            liquidity.get(
                "quality_score"
            )
        ),
        "sudden_liquidity_deterioration": (
            deterioration
        ),
        "reasons": reasons,
    }


def _load_market_state(
    path: str | Path = MARKET_STATE_PATH,
) -> dict[str, Any]:
    try:
        payload = json.loads(
            Path(path).read_text(
                encoding="utf-8"
            )
        )
    except (
        OSError,
        json.JSONDecodeError,
    ):
        return {}

    if not isinstance(
        payload,
        dict,
    ):
        return {}

    return payload


def _bucket_rows(
    bucket: Any,
) -> list[dict[str, Any]]:
    if isinstance(
        bucket,
        list,
    ):
        return [
            row
            for row in bucket
            if isinstance(
                row,
                dict,
            )
        ]

    if not isinstance(
        bucket,
        dict,
    ):
        return []

    for key in (
        "observations",
        "snapshots",
        "history",
    ):
        rows = bucket.get(
            key
        )

        if isinstance(
            rows,
            list,
        ):
            return [
                row
                for row in rows
                if isinstance(
                    row,
                    dict,
                )
            ]

    return [bucket]


def _latest_row(
    rows: list[dict[str, Any]],
) -> dict[str, Any] | None:
    if not rows:
        return None

    decorated = []

    for index, row in enumerate(rows):
        observed_at = _parse_time(
            row.get("observed_at")
            or row.get("timestamp")
            or row.get("captured_at")
        )

        decorated.append(
            (
                observed_at,
                index,
                row,
            )
        )

    decorated.sort(
        key=lambda item: (
            item[0] is not None,
            item[0]
            or datetime.min.replace(
                tzinfo=timezone.utc
            ),
            item[1],
        )
    )

    return decorated[-1][2]


def _score_from_snapshot(
    snapshot: dict[str, Any] | None,
) -> int | None:
    if not isinstance(
        snapshot,
        dict,
    ):
        return None

    existing = _number(
        snapshot.get(
            "score"
        )
    )

    if existing is not None:
        return int(
            existing
        )

    liquidity = (
        snapshot.get(
            "liquidity_usd"
        )
        if snapshot.get(
            "liquidity_usd"
        ) is not None
        else snapshot.get(
            "liquidity"
        )
    )

    volume = (
        snapshot.get(
            "volume_24h_usd"
        )
        if snapshot.get(
            "volume_24h_usd"
        ) is not None
        else snapshot.get(
            "volume_24h"
        )
    )

    buys = (
        snapshot.get(
            "buys_24h"
        )
        if snapshot.get(
            "buys_24h"
        ) is not None
        else snapshot.get(
            "buys"
        )
    )

    sells = (
        snapshot.get(
            "sells_24h"
        )
        if snapshot.get(
            "sells_24h"
        ) is not None
        else snapshot.get(
            "sells"
        )
    )

    if all(
        value is None
        for value in (
            liquidity,
            volume,
            buys,
            sells,
        )
    ):
        return None

    return int(
        calculate_score(
            liquidity,
            volume,
            buys,
            sells,
        )
    )


def _market_rows_by_address(
    payload: dict[str, Any],
) -> dict[str, dict[str, Any]]:

    token_state = (
        payload.get("tokens")
        or {}
    )

    result: dict[
        str,
        dict[str, Any],
    ] = {}

    if isinstance(
        token_state,
        dict,
    ):
        for address, bucket in token_state.items():
            latest = _latest_row(
                _bucket_rows(
                    bucket
                )
            )

            if latest is not None:
                result[
                    str(address)
                ] = latest

    elif isinstance(
        token_state,
        list,
    ):
        grouped: dict[
            str,
            list[dict[str, Any]],
        ] = {}

        for row in token_state:
            if not isinstance(
                row,
                dict,
            ):
                continue

            address = row.get(
                "address"
            )

            if not address:
                continue

            grouped.setdefault(
                str(address),
                [],
            ).append(
                row
            )

        for address, rows in grouped.items():
            latest = _latest_row(
                rows
            )

            if latest is not None:
                result[
                    address
                ] = latest

    return result


def status(
    *,
    limit: int = 25,
    momentum_payload: dict[str, Any] | None = None,
    liquidity_payload: dict[str, Any] | None = None,
    market_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:

    if momentum_payload is None:
        momentum_payload = (
            momentum_status(
                limit=max(
                    100,
                    limit,
                )
            )
        )

    if liquidity_payload is None:
        liquidity_payload = (
            liquidity_status(
                limit=max(
                    100,
                    limit,
                )
            )
        )

    if market_payload is None:
        market_payload = (
            _load_market_state()
        )

    momentum_tokens = {
        str(
            item.get(
                "address"
            )
        ): item
        for item in (
            momentum_payload.get(
                "tokens"
            )
            or []
        )
        if (
            isinstance(
                item,
                dict,
            )
            and item.get(
                "address"
            )
        )
    }

    liquidity_tokens = {
        str(
            item.get(
                "address"
            )
        ): item
        for item in (
            liquidity_payload.get(
                "tokens"
            )
            or []
        )
        if (
            isinstance(
                item,
                dict,
            )
            and item.get(
                "address"
            )
        )
    }

    market_rows = (
        _market_rows_by_address(
            market_payload
        )
    )

    addresses = sorted(
        set(
            momentum_tokens
        )
        | set(
            liquidity_tokens
        )
        | set(
            market_rows
        )
    )

    results = []

    for address in addresses:
        momentum = (
            momentum_tokens.get(
                address,
                {}
            )
        )

        liquidity = (
            liquidity_tokens.get(
                address,
                {}
            )
        )

        market = (
            market_rows.get(
                address,
                {}
            )
        )

        symbol = (
            momentum.get(
                "symbol"
            )
            or liquidity.get(
                "symbol"
            )
            or market.get(
                "symbol"
            )
            or address
        )

        base_score = (
            _score_from_snapshot(
                market
            )
        )

        results.append(
            evaluate_confirmation(
                address=address,
                symbol=str(
                    symbol
                ),
                base_score=base_score,
                momentum=momentum,
                liquidity=liquidity,
            )
        )

    decision_order = {
        "ENTER": 0,
        "WAIT": 1,
        "REJECT": 2,
    }

    results.sort(
        key=lambda item: (
            decision_order.get(
                item.get(
                    "decision"
                ),
                9,
            ),
            -item.get(
                "confirmation_count",
                0,
            ),
            -(
                item.get(
                    "base_score"
                )
                if item.get(
                    "base_score"
                ) is not None
                else -1
            ),
            item.get(
                "symbol",
                "",
            ),
        )
    )

    summary = {
        "ENTER": 0,
        "WAIT": 0,
        "REJECT": 0,
    }

    for item in results:
        decision = item.get(
            "decision",
            "WAIT",
        )

        summary[decision] = (
            summary.get(
                decision,
                0,
            )
            + 1
        )

    return {
        **contract(),
        "tracked_tokens": len(
            results
        ),
        "decision_summary": (
            summary
        ),
        "tokens": results[
            :max(
                1,
                int(limit),
            )
        ],
    }
