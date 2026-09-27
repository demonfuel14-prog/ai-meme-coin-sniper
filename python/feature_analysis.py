"""Feature analysis for the Phase 3 Learning Engine.

This module is descriptive only. It analyzes relationships between
entry-time features and trade outcomes. It does not modify strategies,
promote Challengers, or place trades.
"""

from __future__ import annotations

import math
from statistics import mean, median
from typing import Any

from python.learning_dataset import (
    CORE_FEATURES,
    OPTIONAL_MARKET_FEATURES,
)


FEATURE_ANALYSIS_VERSION = "feature_analysis_v1"

ANALYZABLE_FEATURES = tuple(
    dict.fromkeys(
        [
            *CORE_FEATURES,
            *OPTIONAL_MARKET_FEATURES,
        ]
    )
)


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


def _pearson(
    xs: list[float],
    ys: list[float],
) -> float | None:
    if len(xs) < 2 or len(xs) != len(ys):
        return None

    x_mean = mean(xs)
    y_mean = mean(ys)

    numerator = sum(
        (x - x_mean) * (y - y_mean)
        for x, y in zip(xs, ys)
    )

    x_variance = sum(
        (x - x_mean) ** 2
        for x in xs
    )
    y_variance = sum(
        (y - y_mean) ** 2
        for y in ys
    )

    denominator = math.sqrt(
        x_variance * y_variance
    )

    if denominator == 0:
        return None

    return numerator / denominator


def analyze_feature(
    rows: list[dict[str, Any]],
    feature_name: str,
    minimum_samples: int = 5,
) -> dict[str, Any]:
    available: list[tuple[float, float, str]] = []

    for row in rows:
        features = row.get("features") or {}
        labels = row.get("labels") or {}

        feature_value = _numeric(
            features.get(feature_name)
        )
        pnl = _numeric(
            labels.get("realized_pnl_usd")
        )
        outcome = labels.get("outcome")

        if feature_value is None or pnl is None:
            continue

        available.append(
            (
                feature_value,
                pnl,
                str(outcome),
            )
        )

    total_rows = len(rows)
    available_count = len(available)
    missing_count = total_rows - available_count

    coverage_pct = (
        available_count / total_rows * 100
        if total_rows
        else 0.0
    )

    result: dict[str, Any] = {
        "feature": feature_name,
        "total_rows": total_rows,
        "available": available_count,
        "missing": missing_count,
        "coverage_pct": round(
            coverage_pct,
            2,
        ),
        "minimum_samples": minimum_samples,
        "enough_data": (
            available_count >= minimum_samples
        ),
        "winner_samples": 0,
        "loser_samples": 0,
        "breakeven_samples": 0,
        "overall_mean": None,
        "overall_median": None,
        "winner_mean": None,
        "winner_median": None,
        "loser_mean": None,
        "loser_median": None,
        "winner_minus_loser_mean": None,
        "pnl_correlation": None,
    }

    if not available:
        return result

    values = [
        item[0]
        for item in available
    ]
    pnls = [
        item[1]
        for item in available
    ]

    winner_values = [
        value
        for value, _, outcome in available
        if outcome == "win"
    ]
    loser_values = [
        value
        for value, _, outcome in available
        if outcome == "loss"
    ]
    breakeven_values = [
        value
        for value, _, outcome in available
        if outcome == "breakeven"
    ]

    result["winner_samples"] = len(
        winner_values
    )
    result["loser_samples"] = len(
        loser_values
    )
    result["breakeven_samples"] = len(
        breakeven_values
    )

    result["overall_mean"] = mean(values)
    result["overall_median"] = median(values)

    if winner_values:
        result["winner_mean"] = mean(
            winner_values
        )
        result["winner_median"] = median(
            winner_values
        )

    if loser_values:
        result["loser_mean"] = mean(
            loser_values
        )
        result["loser_median"] = median(
            loser_values
        )

    if winner_values and loser_values:
        result["winner_minus_loser_mean"] = (
            result["winner_mean"]
            - result["loser_mean"]
        )

    if result["enough_data"]:
        result["pnl_correlation"] = _pearson(
            values,
            pnls,
        )

    return result


def analyze_features(
    dataset: dict[str, Any],
    minimum_samples: int = 5,
) -> dict[str, Any]:
    rows = dataset.get("rows") or []

    analyses = {
        feature: analyze_feature(
            rows,
            feature,
            minimum_samples=minimum_samples,
        )
        for feature in ANALYZABLE_FEATURES
    }

    usable_features = [
        feature
        for feature, result in analyses.items()
        if result["enough_data"]
    ]

    unavailable_features = [
        feature
        for feature, result in analyses.items()
        if result["available"] == 0
    ]

    insufficient_features = [
        feature
        for feature, result in analyses.items()
        if result["available"] > 0
        and not result["enough_data"]
    ]

    return {
        "analysis_version":
            FEATURE_ANALYSIS_VERSION,
        "dataset_schema_version":
            dataset.get("schema_version"),
        "rows_analyzed": len(rows),
        "minimum_samples": minimum_samples,
        "features": analyses,
        "usable_features": usable_features,
        "unavailable_features":
            unavailable_features,
        "insufficient_features":
            insufficient_features,
    }
