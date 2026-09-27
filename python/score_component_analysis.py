"""Phase 3 analysis of Champion score components.

Descriptive only. This module reconstructs the current Champion scoring
components from entry-time data and compares them with trade outcomes.
It never changes the Champion strategy.
"""

from __future__ import annotations

import math
from typing import Any

from python.feature_analysis import analyze_feature


SCORE_COMPONENT_ANALYSIS_VERSION = "score_component_analysis_v1"

COMPONENT_FIELDS = (
    "liquidity_points",
    "volume_points",
    "transaction_points",
    "buy_sell_ratio",
)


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


def _liquidity_points(
    liquidity: float | None,
) -> int | None:
    if liquidity is None:
        return None

    if 15_000 <= liquidity < 25_000:
        return 30

    if liquidity >= 10_000:
        return 15

    return 0


def _volume_points(
    volume: float | None,
) -> int | None:
    if volume is None:
        return None

    if volume >= 50_000:
        return 30

    if volume >= 10_000:
        return 15

    return 0


def _transaction_points(
    transactions: int | None,
) -> int | None:
    if transactions is None:
        return None

    if transactions >= 250:
        return 20

    if transactions >= 50:
        return 10

    return 0


def build_score_component_snapshot(
    features: dict[str, Any],
) -> dict[str, Any]:
    liquidity = _numeric(
        features.get("liquidity_at_entry")
    )

    volume = _numeric(
        features.get("volume_24h_at_entry")
    )

    if volume is None:
        volume = _numeric(
            features.get("volume_at_entry")
        )

    buys = _numeric(
        features.get("buys_at_entry")
    )
    sells = _numeric(
        features.get("sells_at_entry")
    )

    transactions = None

    if buys is not None and sells is not None:
        transactions = int(buys) + int(sells)

    liquidity_points = _liquidity_points(
        liquidity
    )
    volume_points = _volume_points(
        volume
    )
    transaction_points = _transaction_points(
        transactions
    )

    buy_sell_ratio = None

    if (
        buys is not None
        and sells is not None
        and sells > 0
    ):
        buy_sell_ratio = buys / sells

    high_transaction_filter = None
    volume_exclusion_filter = None
    buy_pressure_filter = None

    if transactions is not None:
        high_transaction_filter = (
            transactions > 20_000
        )

    if volume is not None:
        volume_exclusion_filter = (
            100_000 <= volume < 250_000
        )

    if buys is not None and sells is not None:
        buy_pressure_filter = (
            sells > 0
            and buys < sells * 1.10
        )

    complete_inputs = all(
        value is not None
        for value in (
            liquidity,
            volume,
            buys,
            sells,
        )
    )

    reconstructed_score = None

    if complete_inputs:
        reconstructed_score = (
            liquidity_points
            + volume_points
            + transaction_points
        )

        if (
            high_transaction_filter
            or volume_exclusion_filter
            or buy_pressure_filter
        ):
            reconstructed_score = 0

    recorded_score = _numeric(
        features.get("score")
    )

    score_match = None

    if (
        reconstructed_score is not None
        and recorded_score is not None
    ):
        score_match = (
            reconstructed_score
            == recorded_score
        )

    return {
        "liquidity_points":
            liquidity_points,
        "volume_points":
            volume_points,
        "transaction_points":
            transaction_points,
        "buy_sell_ratio":
            buy_sell_ratio,
        "high_transaction_filter":
            high_transaction_filter,
        "volume_exclusion_filter":
            volume_exclusion_filter,
        "buy_pressure_filter":
            buy_pressure_filter,
        "reconstructed_score":
            reconstructed_score,
        "recorded_score":
            recorded_score,
        "score_match":
            score_match,
        "complete_inputs":
            complete_inputs,
    }


def analyze_score_components(
    dataset: dict[str, Any],
    minimum_samples: int = 5,
) -> dict[str, Any]:
    rows = dataset.get("rows") or []

    component_rows = []

    audited_scores = 0
    matching_scores = 0
    mismatching_scores = 0

    filter_counts = {
        "high_transaction_filter": 0,
        "volume_exclusion_filter": 0,
        "buy_pressure_filter": 0,
    }

    filter_evaluated = {
        "high_transaction_filter": 0,
        "volume_exclusion_filter": 0,
        "buy_pressure_filter": 0,
    }

    for row in rows:
        snapshot = build_score_component_snapshot(
            row.get("features") or {}
        )

        component_rows.append(
            {
                "features": snapshot,
                "labels": row.get("labels") or {},
            }
        )

        if snapshot["score_match"] is not None:
            audited_scores += 1

            if snapshot["score_match"]:
                matching_scores += 1
            else:
                mismatching_scores += 1

        for filter_name in filter_counts:
            filter_value = snapshot[filter_name]

            if filter_value is not None:
                filter_evaluated[filter_name] += 1

            if filter_value is True:
                filter_counts[filter_name] += 1

    analyses = {
        component: analyze_feature(
            component_rows,
            component,
            minimum_samples=minimum_samples,
        )
        for component in COMPONENT_FIELDS
    }

    usable_components = [
        component
        for component, result in analyses.items()
        if result["enough_data"]
    ]

    unavailable_components = [
        component
        for component, result in analyses.items()
        if result["available"] == 0
    ]

    match_pct = (
        matching_scores / audited_scores * 100
        if audited_scores
        else None
    )

    return {
        "analysis_version":
            SCORE_COMPONENT_ANALYSIS_VERSION,
        "rows_analyzed": len(rows),
        "minimum_samples": minimum_samples,
        "components": analyses,
        "usable_components":
            usable_components,
        "unavailable_components":
            unavailable_components,
        "score_reconstruction": {
            "audited": audited_scores,
            "matches": matching_scores,
            "mismatches": mismatching_scores,
            "match_pct": (
                round(match_pct, 2)
                if match_pct is not None
                else None
            ),
        },
        "hard_filter_counts": filter_counts,
        "hard_filter_evaluated": filter_evaluated,
    }
