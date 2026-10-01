from __future__ import annotations

import json
import math
import statistics

from datetime import (
    datetime,
    timedelta,
    timezone,
)
from pathlib import Path
from typing import Any, Iterable


from python.phase22_winrate_intelligence import (
    MARKET_STATE_PATH,
)


VERSION = (
    "phase24_liquidity_quality_intelligence_v1"
)

WINDOW_MINUTES = 15


def contract() -> dict[str, Any]:
    return {
        "version": VERSION,
        "simulation_only": True,
        "research_only": True,
        "controls_entries": False,
        "production_champion_mutation_allowed": False,
        "automatic_production_promotion_allowed": False,
        "live_execution_allowed": False,
        "window_minutes": WINDOW_MINUTES,
    }


def _number(
    value: Any,
) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(number):
        return None

    return number


def _parse_time(
    value: Any,
) -> datetime | None:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(
                tzinfo=timezone.utc
            )

        return value

    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(
            str(value)
            .strip()
            .replace(
                "Z",
                "+00:00",
            )
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(
                tzinfo=timezone.utc
            )

        return parsed

    except (TypeError, ValueError):
        return None


def _value(
    snapshot: dict[str, Any],
    *keys: str,
) -> float | None:
    for key in keys:
        value = _number(
            snapshot.get(key)
        )

        if value is not None:
            return value

    return None


def _pct_change(
    start: float | None,
    end: float | None,
) -> float | None:
    if (
        start is None
        or end is None
        or start == 0
    ):
        return None

    return (
        (end - start)
        / abs(start)
        * 100.0
    )


def _clamp(
    value: float,
    low: float = 0.0,
    high: float = 100.0,
) -> float:
    return max(
        low,
        min(
            high,
            value,
        ),
    )


def _grade(
    score: float,
) -> str:
    if score >= 85:
        return "A"

    if score >= 70:
        return "B"

    if score >= 55:
        return "C"

    if score >= 40:
        return "D"

    return "F"


def _turnover_quality_score(
    ratio: float | None,
) -> float:
    if ratio is None:
        return 0.0

    if 0.50 <= ratio <= 3.0:
        return 100.0

    if 0.20 <= ratio <= 5.0:
        return 80.0

    if 0.05 <= ratio <= 8.0:
        return 55.0

    return 25.0


def analyze_observations(
    observations: Iterable[
        dict[str, Any]
    ],
    *,
    address: str | None = None,
) -> dict[str, Any]:

    rows = [
        dict(item)
        for item in observations
        if isinstance(
            item,
            dict,
        )
    ]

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

    rows = [
        item[2]
        for item in decorated
    ]

    if not rows:
        return {
            **contract(),
            "address": address,
            "symbol": address,
            "grade": "COLLECTING",
            "quality_score": None,
            "observation_count": 0,
            "liquidity_usd": None,
            "volume_24h_usd": None,
            "volume_to_liquidity": None,
            "turnover": None,
            "liquidity_trend_pct": None,
            "liquidity_stability_score": None,
            "sudden_deterioration": False,
            "evidence": [
                "No liquidity observations yet."
            ],
        }

    latest = rows[-1]

    latest_time = _parse_time(
        latest.get("observed_at")
        or latest.get("timestamp")
        or latest.get("captured_at")
    )

    if latest_time is not None:
        cutoff = (
            latest_time
            - timedelta(
                minutes=WINDOW_MINUTES
            )
        )

        recent = []

        for observed_at, _, row in decorated:
            if (
                observed_at is not None
                and observed_at >= cutoff
            ):
                recent.append(row)

    else:
        recent = rows[-6:]

    liquidity_values = []

    for row in recent:
        value = _value(
            row,
            "liquidity_usd",
            "liquidity",
        )

        if (
            value is not None
            and value > 0
        ):
            liquidity_values.append(
                value
            )

    current_liquidity = _value(
        latest,
        "liquidity_usd",
        "liquidity",
    )

    current_volume = _value(
        latest,
        "volume_24h_usd",
        "volume_24h",
        "volume",
    )

    turnover = None

    if (
        current_volume is not None
        and current_liquidity is not None
        and current_liquidity > 0
    ):
        turnover = (
            current_volume
            / current_liquidity
        )

    symbol = (
        latest.get("symbol")
        or latest.get("name")
        or address
        or "UNKNOWN"
    )

    if len(liquidity_values) < 2:
        return {
            **contract(),
            "address": address,
            "symbol": symbol,
            "grade": "COLLECTING",
            "quality_score": None,
            "observation_count": len(
                recent
            ),
            "liquidity_usd": (
                current_liquidity
            ),
            "volume_24h_usd": (
                current_volume
            ),
            "volume_to_liquidity": (
                round(
                    turnover,
                    4,
                )
                if turnover is not None
                else None
            ),
            "turnover": (
                round(
                    turnover,
                    4,
                )
                if turnover is not None
                else None
            ),
            "liquidity_trend_pct": None,
            "liquidity_stability_score": None,
            "sudden_deterioration": False,
            "evidence": [
                (
                    "Need at least two recent "
                    "liquidity observations."
                )
            ],
        }

    mean_liquidity = (
        sum(liquidity_values)
        / len(liquidity_values)
    )

    if mean_liquidity > 0:
        coefficient_of_variation = (
            statistics.pstdev(
                liquidity_values
            )
            / mean_liquidity
        )
    else:
        coefficient_of_variation = 1.0

    stability_score = _clamp(
        100.0
        - coefficient_of_variation
        * 400.0
    )

    liquidity_trend = _pct_change(
        liquidity_values[0],
        liquidity_values[-1],
    )

    previous_change = _pct_change(
        liquidity_values[-2],
        liquidity_values[-1],
    )

    recent_peak = max(
        liquidity_values
    )

    peak_change = _pct_change(
        recent_peak,
        liquidity_values[-1],
    )

    sudden_deterioration = bool(
        (
            previous_change is not None
            and previous_change <= -15.0
        )
        or
        (
            peak_change is not None
            and peak_change <= -25.0
        )
    )

    trend_score = _clamp(
        50.0
        + (
            liquidity_trend
            if liquidity_trend is not None
            else 0.0
        )
        * 2.0
    )

    turnover_quality = (
        _turnover_quality_score(
            turnover
        )
    )

    quality_score = (
        0.50 * stability_score
        + 0.25 * trend_score
        + 0.25 * turnover_quality
    )

    if sudden_deterioration:
        quality_score -= 35.0

    quality_score = round(
        _clamp(
            quality_score
        ),
        2,
    )

    evidence = [
        (
            "15m liquidity stability "
            f"{stability_score:.1f}/100."
        ),
        (
            (
                "Liquidity trend "
                f"{liquidity_trend:+.2f}%."
            )
            if liquidity_trend is not None
            else "Liquidity trend unavailable."
        ),
        (
            (
                "Volume/liquidity turnover "
                f"{turnover:.2f}x."
            )
            if turnover is not None
            else (
                "Volume/liquidity turnover "
                "unavailable."
            )
        ),
    ]

    if sudden_deterioration:
        evidence.append(
            (
                "Sudden liquidity "
                "deterioration detected."
            )
        )
    else:
        evidence.append(
            (
                "No sudden liquidity "
                "deterioration detected."
            )
        )

    return {
        **contract(),
        "address": address,
        "symbol": symbol,
        "grade": _grade(
            quality_score
        ),
        "quality_score": quality_score,
        "observation_count": len(
            recent
        ),
        "liquidity_usd": (
            current_liquidity
        ),
        "volume_24h_usd": (
            current_volume
        ),
        "volume_to_liquidity": (
            round(
                turnover,
                4,
            )
            if turnover is not None
            else None
        ),
        "turnover": (
            round(
                turnover,
                4,
            )
            if turnover is not None
            else None
        ),
        "liquidity_trend_pct": (
            round(
                liquidity_trend,
                4,
            )
            if liquidity_trend is not None
            else None
        ),
        "liquidity_stability_score": (
            round(
                stability_score,
                2,
            )
        ),
        "sudden_deterioration": (
            sudden_deterioration
        ),
        "evidence": evidence,
    }


def _load_json(
    path: str | Path,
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


def _token_observations(
    bucket: Any,
) -> list[dict[str, Any]]:
    if isinstance(
        bucket,
        list,
    ):
        return [
            item
            for item in bucket
            if isinstance(
                item,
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
        value = bucket.get(key)

        if isinstance(
            value,
            list,
        ):
            return [
                item
                for item in value
                if isinstance(
                    item,
                    dict,
                )
            ]

    if any(
        key in bucket
        for key in (
            "liquidity_usd",
            "liquidity",
            "volume_24h_usd",
            "volume_24h",
        )
    ):
        return [bucket]

    return []


def status(
    *,
    limit: int = 25,
    market_path: str | Path = MARKET_STATE_PATH,
) -> dict[str, Any]:

    state = _load_json(
        market_path
    )

    token_state = (
        state.get("tokens")
        or {}
    )

    results = []

    if isinstance(
        token_state,
        dict,
    ):
        for address, bucket in token_state.items():
            results.append(
                analyze_observations(
                    _token_observations(
                        bucket
                    ),
                    address=str(
                        address
                    ),
                )
            )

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

        for address, observations in grouped.items():
            results.append(
                analyze_observations(
                    observations,
                    address=address,
                )
            )

    grade_order = {
        "A": 0,
        "B": 1,
        "C": 2,
        "D": 3,
        "F": 4,
        "COLLECTING": 5,
    }

    results.sort(
        key=lambda item: (
            grade_order.get(
                item.get("grade"),
                9,
            ),
            -(
                item.get(
                    "quality_score"
                )
                if item.get(
                    "quality_score"
                ) is not None
                else -1
            ),
            (
                item.get("symbol")
                or item.get("address")
                or ""
            ),
        )
    )

    summary = {
        "A": 0,
        "B": 0,
        "C": 0,
        "D": 0,
        "F": 0,
        "COLLECTING": 0,
        "deteriorating": 0,
    }

    for item in results:
        grade = item.get(
            "grade",
            "COLLECTING",
        )

        summary[grade] = (
            summary.get(
                grade,
                0,
            )
            + 1
        )

        if item.get(
            "sudden_deterioration"
        ):
            summary[
                "deteriorating"
            ] += 1

    return {
        **contract(),
        "tracked_tokens": len(
            results
        ),
        "grade_summary": summary,
        "tokens": results[
            :max(
                1,
                int(limit),
            )
        ],
    }
