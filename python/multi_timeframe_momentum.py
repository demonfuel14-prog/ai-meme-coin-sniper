"""Research-only 1m/5m/15m momentum intelligence."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from python.storage_paths import data_path


VERSION = "multi_timeframe_momentum_v1"

MARKET_STATE_PATH = data_path(
    "phase22_market_observations.json"
)

TIMEFRAMES = (1, 5, 15)


def contract() -> dict[str, Any]:
    """
    Hard safety boundary.

    This engine produces research evidence only.
    It cannot place trades, alter the Production Champion,
    or automatically promote a strategy.
    """
    return {
        "version": VERSION,
        "simulation_only": True,
        "research_only": True,
        "controls_entries": False,
        "production_champion_mutation_allowed": False,
        "automatic_production_promotion_allowed": False,
        "live_execution_allowed": False,
        "timeframes_minutes": list(TIMEFRAMES),
    }


def _num(value: Any) -> float | None:
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(value):
        return None

    return value


def _time(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        result = value

    elif isinstance(value, str) and value.strip():
        text = value.strip()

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

    return result.astimezone(timezone.utc)


def _nested(
    item: Any,
    *keys: str,
) -> Any:
    value = item

    for key in keys:
        if not isinstance(value, dict):
            return None

        value = value.get(key)

    return value


def _first(
    item: dict[str, Any],
    *paths: tuple[str, ...],
) -> float | None:
    for path in paths:
        value = _num(
            _nested(item, *path)
        )

        if value is not None:
            return value

    return None


def _stamp(
    item: dict[str, Any],
) -> datetime | None:
    for key in (
        "observed_at",
        "timestamp",
        "recorded_at",
        "updated_at",
    ):
        value = _time(
            item.get(key)
        )

        if value is not None:
            return value

    return None


def _price(
    item: dict[str, Any],
) -> float | None:
    return _first(
        item,
        ("price_usd",),
        ("price",),
        ("priceUsd",),
        ("market_price",),
    )


def _liquidity(
    item: dict[str, Any],
) -> float | None:
    return _first(
        item,
        ("liquidity_usd",),
        ("liquidity",),
        ("liquidityUsd",),
        ("liquidity", "usd"),
    )


def _volume(
    item: dict[str, Any],
) -> float | None:
    return _first(
        item,
        ("volume_24h_usd",),
        ("volume_24h",),
        ("volume24hUsd",),
        ("volume_windows", "h24"),
        ("volume", "h24"),
    )


def _buys(
    item: dict[str, Any],
) -> float | None:
    return _first(
        item,
        ("buys_24h",),
        ("buys",),
        ("buys24h",),
        (
            "transaction_windows",
            "h24",
            "buys",
        ),
        (
            "txns",
            "h24",
            "buys",
        ),
    )


def _sells(
    item: dict[str, Any],
) -> float | None:
    return _first(
        item,
        ("sells_24h",),
        ("sells",),
        ("sells24h",),
        (
            "transaction_windows",
            "h24",
            "sells",
        ),
        (
            "txns",
            "h24",
            "sells",
        ),
    )


def _observations(
    payload: Any,
) -> list[dict[str, Any]]:
    """
    Support both Phase 22 market-state layouts:

    tokens[address] = [snapshots...]

    and

    tokens[address] = {
        "observations": [snapshots...]
    }
    """

    if isinstance(payload, list):
        rows = payload

    elif isinstance(payload, dict):
        rows = next(
            (
                payload[key]
                for key in (
                    "observations",
                    "snapshots",
                    "history",
                    "records",
                )
                if isinstance(
                    payload.get(key),
                    list,
                )
            ),
            (
                [payload]
                if _stamp(payload)
                else []
            ),
        )

    else:
        rows = []

    rows = [
        row
        for row in rows
        if (
            isinstance(row, dict)
            and _stamp(row) is not None
        )
    ]

    return sorted(
        rows,
        key=_stamp,
    )


def _pct(
    current: float | None,
    old: float | None,
) -> float | None:
    if (
        current is None
        or old is None
        or abs(old) <= 1e-18
    ):
        return None

    return (
        (current - old)
        / abs(old)
        * 100.0
    )


def _anchor(
    rows: list[dict[str, Any]],
    minutes: int,
) -> dict[str, Any] | None:
    """
    Select the closest observation at-or-before
    the requested timeframe boundary.

    This prevents future-data leakage.
    """

    if len(rows) < 2:
        return None

    latest = _stamp(rows[-1])

    if latest is None:
        return None

    target = minutes * 60.0

    choices = []

    for row in rows[:-1]:
        row_time = _stamp(row)

        if row_time is None:
            continue

        age = (
            latest - row_time
        ).total_seconds()

        if age >= target:
            choices.append(
                (
                    age - target,
                    row,
                )
            )

    if not choices:
        return None

    error, row = min(
        choices,
        key=lambda pair: pair[0],
    )

    tolerance = max(
        90.0,
        target * 0.50,
    )

    if error > tolerance:
        return None

    return row


def _window_pressure(
    item: dict[str, Any],
    window: str,
) -> float | None:
    for container in (
        "transaction_windows",
        "txns",
    ):
        buys = _num(
            _nested(
                item,
                container,
                window,
                "buys",
            )
        )

        sells = _num(
            _nested(
                item,
                container,
                window,
                "sells",
            )
        )

        if (
            buys is not None
            and sells is not None
            and buys + sells > 0
        ):
            return (
                buys
                / (buys + sells)
            )

    value = _num(
        item.get(
            f"buy_pressure_{window}"
        )
    )

    if value is None:
        return None

    return max(
        0.0,
        min(
            1.0,
            value,
        ),
    )


def _delta_pressure(
    latest: dict[str, Any],
    old: dict[str, Any],
) -> tuple[float | None, str]:
    """
    Estimate short-window order-flow pressure using
    changes in rolling transaction counters.

    The source is explicitly returned so research can
    distinguish exact Dexscreener m5 pressure from
    derived observation-delta pressure.
    """

    values = (
        _buys(latest),
        _sells(latest),
        _buys(old),
        _sells(old),
    )

    if all(
        value is not None
        for value in values
    ):
        latest_buys = values[0]
        latest_sells = values[1]
        old_buys = values[2]
        old_sells = values[3]

        buy_delta = max(
            0.0,
            latest_buys - old_buys,
        )

        sell_delta = max(
            0.0,
            latest_sells - old_sells,
        )

        total = (
            buy_delta
            + sell_delta
        )

        if total > 0:
            return (
                buy_delta / total,
                "rolling_24h_counter_delta",
            )

    latest_buys = _buys(latest)
    latest_sells = _sells(latest)

    if (
        latest_buys is not None
        and latest_sells is not None
        and latest_buys + latest_sells > 0
    ):
        return (
            latest_buys
            / (
                latest_buys
                + latest_sells
            ),
            "latest_24h_snapshot",
        )

    return (
        None,
        "unavailable",
    )


def _direct_m5_price(
    item: dict[str, Any],
) -> float | None:
    return _first(
        item,
        (
            "price_change_windows",
            "m5",
        ),
        (
            "price_change",
            "m5",
        ),
        (
            "price_change_m5_pct",
        ),
    )


def _score(
    price: float | None,
    pressure: float | None,
    liquidity: float | None,
    volume: float | None,
) -> tuple[str, float, float]:
    """
    Research-only composite.

    Price carries the most directional weight.
    Buy/sell pressure and liquidity confirm direction.
    Volume contributes to momentum strength.

    This score DOES NOT control entries.
    """

    parts = []
    weights = []

    if price is not None:
        parts.append(
            math.tanh(
                price / 8.0
            )
        )
        weights.append(
            0.55
        )

    if pressure is not None:
        parts.append(
            max(
                -1.0,
                min(
                    1.0,
                    (
                        pressure
                        - 0.5
                    )
                    * 2.0,
                ),
            )
        )
        weights.append(
            0.25
        )

    if liquidity is not None:
        parts.append(
            math.tanh(
                liquidity / 10.0
            )
        )
        weights.append(
            0.20
        )

    if not parts:
        return (
            "UNKNOWN",
            0.0,
            0.0,
        )

    direction_score = (
        sum(
            value * weight
            for value, weight
            in zip(
                parts,
                weights,
            )
        )
        / sum(weights)
    )

    volume_activity = (
        min(
            abs(volume) / 10.0,
            1.0,
        )
        if volume is not None
        else 0.0
    )

    strength = min(
        100.0,
        (
            abs(direction_score)
            * 80.0
        )
        + (
            volume_activity
            * 20.0
        ),
    )

    if direction_score >= 0.15:
        direction = "BULLISH"

    elif direction_score <= -0.15:
        direction = "BEARISH"

    else:
        direction = "NEUTRAL"

    return (
        direction,
        round(
            strength,
            2,
        ),
        round(
            direction_score,
            6,
        ),
    )


def _label(
    strength: float,
    available: bool = True,
) -> str:
    if not available:
        return "COLLECTING"

    if strength >= 75.0:
        return "VERY STRONG"

    if strength >= 50.0:
        return "STRONG"

    if strength >= 25.0:
        return "MODERATE"

    return "WEAK"


def analyze_timeframe(
    rows: list[dict[str, Any]],
    minutes: int,
) -> dict[str, Any]:
    if not rows:
        return {
            "minutes": minutes,
            "available": False,
            "direction": "UNKNOWN",
            "strength": 0.0,
            "strength_label": "COLLECTING",
            "reason": "no_observations",
        }

    latest = rows[-1]

    old = _anchor(
        rows,
        minutes,
    )

    direct_price = (
        _direct_m5_price(latest)
        if minutes == 5
        else None
    )

    if (
        old is None
        and direct_price is None
    ):
        return {
            "minutes": minutes,
            "available": False,
            "direction": "UNKNOWN",
            "strength": 0.0,
            "strength_label": "COLLECTING",
            "reason": "insufficient_history",
            "latest_observed_at": (
                _stamp(latest).isoformat()
            ),
        }

    if old is not None:
        price = _pct(
            _price(latest),
            _price(old),
        )

        volume = _pct(
            _volume(latest),
            _volume(old),
        )

        liquidity = _pct(
            _liquidity(latest),
            _liquidity(old),
        )

        (
            pressure,
            pressure_source,
        ) = _delta_pressure(
            latest,
            old,
        )

    else:
        price = None
        volume = None
        liquidity = None
        pressure = None
        pressure_source = "unavailable"

    if price is None:
        price = direct_price

    if minutes == 5:
        direct_pressure = (
            _window_pressure(
                latest,
                "m5",
            )
        )

        if direct_pressure is not None:
            pressure = (
                direct_pressure
            )

            pressure_source = (
                "dexscreener_m5_window"
            )

    (
        direction,
        strength,
        direction_score,
    ) = _score(
        price,
        pressure,
        liquidity,
        volume,
    )

    return {
        "minutes": minutes,
        "available": True,
        "direction": direction,
        "strength": strength,
        "strength_label": (
            _label(strength)
        ),
        "direction_score": (
            direction_score
        ),
        "price_change_pct": (
            round(price, 6)
            if price is not None
            else None
        ),
        "volume_change_pct": (
            round(volume, 6)
            if volume is not None
            else None
        ),
        "buy_pressure": (
            round(pressure, 6)
            if pressure is not None
            else None
        ),
        "buy_pressure_pct": (
            round(
                pressure * 100.0,
                2,
            )
            if pressure is not None
            else None
        ),
        "buy_pressure_source": (
            pressure_source
        ),
        "liquidity_change_pct": (
            round(
                liquidity,
                6,
            )
            if liquidity is not None
            else None
        ),
        "latest_observed_at": (
            _stamp(latest).isoformat()
        ),
        "anchor_observed_at": (
            _stamp(old).isoformat()
            if old
            else None
        ),
    }


def analyze_observations(
    rows: list[dict[str, Any]],
    *,
    address: str = "",
    symbol: str | None = None,
) -> dict[str, Any]:
    frames = {
        f"{minutes}m": (
            analyze_timeframe(
                rows,
                minutes,
            )
        )
        for minutes in TIMEFRAMES
    }

    weights = {
        1: 0.25,
        5: 0.35,
        15: 0.40,
    }

    available = [
        (
            minutes,
            frames[f"{minutes}m"],
        )
        for minutes in TIMEFRAMES
        if frames[
            f"{minutes}m"
        ]["available"]
    ]

    if available:
        total_weight = sum(
            weights[minutes]
            for minutes, _
            in available
        )

        score = (
            sum(
                frame[
                    "direction_score"
                ]
                * weights[minutes]
                for minutes, frame
                in available
            )
            / total_weight
        )

        strength = (
            sum(
                frame["strength"]
                * weights[minutes]
                for minutes, frame
                in available
            )
            / total_weight
        )

        if score >= 0.15:
            direction = "BULLISH"

        elif score <= -0.15:
            direction = "BEARISH"

        else:
            direction = "NEUTRAL"

    else:
        score = 0.0
        strength = 0.0
        direction = "UNKNOWN"

    latest = (
        rows[-1]
        if rows
        else {}
    )

    return {
        "address": address,
        "symbol": (
            symbol
            or latest.get("symbol")
        ),
        "observation_count": (
            len(rows)
        ),
        "direction": direction,
        "strength": round(
            strength,
            2,
        ),
        "strength_label": (
            _label(
                strength,
                bool(available),
            )
        ),
        "direction_score": round(
            score,
            6,
        ),
        "available_timeframes": (
            len(available)
        ),
        "timeframes": frames,
    }


def analyze_market_state(
    state: dict[str, Any],
    *,
    limit: int = 25,
) -> dict[str, Any]:
    tokens = (
        state.get("tokens")
        if isinstance(
            state,
            dict,
        )
        else {}
    )

    if not isinstance(
        tokens,
        dict,
    ):
        tokens = {}

    results = []

    for address, payload in tokens.items():
        rows = _observations(
            payload
        )

        if not rows:
            continue

        symbol = (
            payload.get("symbol")
            if isinstance(
                payload,
                dict,
            )
            else None
        )

        results.append(
            analyze_observations(
                rows,
                address=str(address),
                symbol=symbol,
            )
        )

    results.sort(
        key=lambda item: (
            -item[
                "available_timeframes"
            ],
            -item["strength"],
            str(
                item.get("symbol")
                or item["address"]
            ),
        )
    )

    return {
        **contract(),
        "tracked_tokens": (
            len(results)
        ),
        "market_summary": {
            "bullish": sum(
                item["direction"]
                == "BULLISH"
                for item in results
            ),
            "bearish": sum(
                item["direction"]
                == "BEARISH"
                for item in results
            ),
            "neutral": sum(
                item["direction"]
                == "NEUTRAL"
                for item in results
            ),
            "collecting": sum(
                item["direction"]
                == "UNKNOWN"
                for item in results
            ),
        },
        "tokens": results[
            :max(
                1,
                int(limit),
            )
        ],
    }


def status(
    path: str | Path = MARKET_STATE_PATH,
    *,
    limit: int = 25,
) -> dict[str, Any]:
    path = Path(path)

    if not path.exists():
        return analyze_market_state(
            {
                "tokens": {}
            },
            limit=limit,
        )

    try:
        state = json.loads(
            path.read_text(
                encoding="utf-8"
            )
        )

    except (
        OSError,
        json.JSONDecodeError,
    ):
        state = {
            "tokens": {}
        }

    return analyze_market_state(
        state,
        limit=limit,
    )
