"""Statistical evidence for Phase 4 Challenger experiments."""

import math
from statistics import NormalDist, mean, median, stdev
from typing import Any


EXPERIMENT_EVIDENCE_VERSION = "experiment_evidence_v1"
CONFIDENCE_LEVEL = 0.95


def _finite_float(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(result):
        return None

    return result


def _closed_trade_pnls(
    summary: dict[str, Any],
) -> list[float]:
    closed_trades = summary.get(
        "closed_trades",
        [],
    )

    if not isinstance(closed_trades, list):
        return []

    pnls: list[float] = []

    for trade in closed_trades:
        if not isinstance(trade, dict):
            continue

        pnl = _finite_float(
            trade.get("realized_pnl_usd")
        )

        if pnl is not None:
            pnls.append(pnl)

    return pnls


def _sample_statistics(
    pnls: list[float],
) -> dict[str, Any]:
    if not pnls:
        return {
            "trade_count": 0,
            "mean_pnl_usd": None,
            "median_pnl_usd": None,
            "sample_stdev_pnl_usd": None,
        }

    return {
        "trade_count": len(pnls),
        "mean_pnl_usd": mean(pnls),
        "median_pnl_usd": median(pnls),
        "sample_stdev_pnl_usd": (
            stdev(pnls)
            if len(pnls) >= 2
            else None
        ),
    }


def calculate_experiment_evidence(
    champion_summary: dict[str, Any],
    challenger_summary: dict[str, Any],
) -> dict[str, Any]:
    """Compare realized P&L distributions without making a decision."""

    champion_pnls = _closed_trade_pnls(
        champion_summary
    )
    challenger_pnls = _closed_trade_pnls(
        challenger_summary
    )

    champion = _sample_statistics(
        champion_pnls
    )
    challenger = _sample_statistics(
        challenger_pnls
    )

    champion_mean = champion[
        "mean_pnl_usd"
    ]
    challenger_mean = challenger[
        "mean_pnl_usd"
    ]

    champion_median = champion[
        "median_pnl_usd"
    ]
    challenger_median = challenger[
        "median_pnl_usd"
    ]

    mean_difference = (
        challenger_mean - champion_mean
        if (
            champion_mean is not None
            and challenger_mean is not None
        )
        else None
    )

    median_difference = (
        challenger_median - champion_median
        if (
            champion_median is not None
            and challenger_median is not None
        )
        else None
    )

    confidence_interval_available = (
        champion["trade_count"] >= 2
        and challenger["trade_count"] >= 2
    )

    standard_error = None
    ci_lower = None
    ci_upper = None
    interval_excludes_zero = None

    if confidence_interval_available:
        champion_stdev = champion[
            "sample_stdev_pnl_usd"
        ]
        challenger_stdev = challenger[
            "sample_stdev_pnl_usd"
        ]

        standard_error = math.sqrt(
            (
                champion_stdev ** 2
                / champion["trade_count"]
            )
            + (
                challenger_stdev ** 2
                / challenger["trade_count"]
            )
        )

        z_score = NormalDist().inv_cdf(
            0.5 + CONFIDENCE_LEVEL / 2.0
        )

        margin = (
            z_score * standard_error
        )

        ci_lower = (
            mean_difference - margin
        )
        ci_upper = (
            mean_difference + margin
        )

        interval_excludes_zero = (
            ci_lower > 0.0
            or ci_upper < 0.0
        )

    return {
        "evidence_version": (
            EXPERIMENT_EVIDENCE_VERSION
        ),
        "method": (
            "independent_mean_difference_"
            "normal_approximation"
        ),
        "confidence_level": CONFIDENCE_LEVEL,
        "champion": champion,
        "challenger": challenger,
        "deltas": {
            "mean_pnl_usd": mean_difference,
            "median_pnl_usd": (
                median_difference
            ),
        },
        "mean_pnl_confidence_interval": {
            "available": (
                confidence_interval_available
            ),
            "standard_error_usd": (
                standard_error
            ),
            "lower_usd": ci_lower,
            "upper_usd": ci_upper,
            "excludes_zero": (
                interval_excludes_zero
            ),
        },
    }
