import math

import pytest

from python.experiment_evidence import (
    CONFIDENCE_LEVEL,
    EXPERIMENT_EVIDENCE_VERSION,
    calculate_experiment_evidence,
)

from python.challenger_testing import (
    compare_final_test_performance,
)


def _summary(*pnls):
    return {
        "closed_trades": [
            {"realized_pnl_usd": pnl}
            for pnl in pnls
        ]
    }

def test_experiment_evidence_compares_realized_pnl_samples():
    evidence = calculate_experiment_evidence(
        _summary(10, -5, 5, -2),
        _summary(14, -3, 9, 0),
    )

    assert evidence["evidence_version"] == (
        EXPERIMENT_EVIDENCE_VERSION
    )
    assert evidence["confidence_level"] == (
        CONFIDENCE_LEVEL
    )

    champion = evidence["champion"]
    challenger = evidence["challenger"]

    assert champion["trade_count"] == 4
    assert challenger["trade_count"] == 4

    assert champion[
        "mean_pnl_usd"
    ] == pytest.approx(2.0)

    assert challenger[
        "mean_pnl_usd"
    ] == pytest.approx(5.0)

    assert champion[
        "median_pnl_usd"
    ] == pytest.approx(1.5)

    assert challenger[
        "median_pnl_usd"
    ] == pytest.approx(4.5)

    assert evidence["deltas"][
        "mean_pnl_usd"
    ] == pytest.approx(3.0)

    assert evidence["deltas"][
        "median_pnl_usd"
    ] == pytest.approx(3.0)

    interval = evidence[
        "mean_pnl_confidence_interval"
    ]

    assert interval["available"] is True
    assert interval[
        "standard_error_usd"
    ] == pytest.approx(5.196152423)

    assert interval[
        "lower_usd"
    ] == pytest.approx(-7.184271607)

    assert interval[
        "upper_usd"
    ] == pytest.approx(13.184271607)

    assert interval["excludes_zero"] is False


def test_confidence_interval_can_exclude_zero():
    evidence = calculate_experiment_evidence(
        _summary(-10, -9, -11, -10),
        _summary(10, 9, 11, 10),
    )

    interval = evidence[
        "mean_pnl_confidence_interval"
    ]

    assert evidence["deltas"][
        "mean_pnl_usd"
    ] == pytest.approx(20.0)

    assert interval["available"] is True
    assert interval["lower_usd"] > 0.0
    assert interval["upper_usd"] > 0.0
    assert interval["excludes_zero"] is True


def test_confidence_interval_requires_two_trades_per_side():
    evidence = calculate_experiment_evidence(
        _summary(1),
        _summary(2),
    )

    assert evidence["deltas"][
        "mean_pnl_usd"
    ] == pytest.approx(1.0)

    interval = evidence[
        "mean_pnl_confidence_interval"
    ]

    assert interval["available"] is False
    assert interval["standard_error_usd"] is None
    assert interval["lower_usd"] is None
    assert interval["upper_usd"] is None
    assert interval["excludes_zero"] is None


def test_nonfinite_and_invalid_pnl_are_excluded():
    evidence = calculate_experiment_evidence(
        {
            "closed_trades": [
                {"realized_pnl_usd": 5},
                {"realized_pnl_usd": float("nan")},
                {"realized_pnl_usd": float("inf")},
                {"realized_pnl_usd": "bad"},
                {},
                None,
            ]
        },
        _summary(2, 4),
    )

    assert evidence["champion"][
        "trade_count"
    ] == 1

    assert evidence["champion"][
        "mean_pnl_usd"
    ] == pytest.approx(5.0)

    assert evidence[
        "mean_pnl_confidence_interval"
    ]["available"] is False


def test_zero_variance_samples_are_deterministic():
    evidence = calculate_experiment_evidence(
        _summary(1, 1, 1),
        _summary(2, 2, 2),
    )

    interval = evidence[
        "mean_pnl_confidence_interval"
    ]

    assert evidence["deltas"][
        "mean_pnl_usd"
    ] == pytest.approx(1.0)

    assert interval[
        "standard_error_usd"
    ] == pytest.approx(0.0)

    assert interval[
        "lower_usd"
    ] == pytest.approx(1.0)

    assert interval[
        "upper_usd"
    ] == pytest.approx(1.0)

    assert interval["excludes_zero"] is True


def test_statistical_evidence_is_informational_only():
    champion_summary = {
        "total_pnl": 100.0,
        "win_rate": 50.0,
        "profit_factor": 1.5,
        "closed_trades": [
            {"realized_pnl_usd": -10.0},
            {"realized_pnl_usd": -9.0},
            {"realized_pnl_usd": -11.0},
            {"realized_pnl_usd": -10.0},
        ],
    }

    challenger_summary = {
        "total_pnl": 110.0,
        "win_rate": 40.0,
        "profit_factor": 1.0,
        "closed_trades": [
            {"realized_pnl_usd": 10.0},
            {"realized_pnl_usd": 9.0},
            {"realized_pnl_usd": 11.0},
            {"realized_pnl_usd": 10.0},
        ],
    }

    comparison = compare_final_test_performance(
        champion_summary,
        challenger_summary,
    )

    evidence = comparison[
        "statistical_evidence"
    ]

    assert evidence["deltas"][
        "mean_pnl_usd"
    ] == pytest.approx(20.0)

    interval = evidence[
        "mean_pnl_confidence_interval"
    ]

    assert interval["available"] is True
    assert interval["lower_usd"] > 0.0
    assert interval["upper_usd"] > 0.0
    assert interval["excludes_zero"] is True

    # Statistical evidence is informational in Step 8.
    # It must not override the existing 2-of-3 rule.
    assert comparison["pnl_better"] is True
    assert comparison["win_rate_better"] is False
    assert comparison[
        "profit_factor_better"
    ] is False
    assert comparison["improvements"] == 1
    assert comparison[
        "challenger_beats_champion"
    ] is False

