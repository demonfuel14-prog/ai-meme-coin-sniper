import pytest

from python.entry_analysis import (
    ENTRY_ANALYSIS_VERSION,
    analyze_entry_quality,
    analyze_failed_buy_executions,
    analyze_partial_fill_pattern,
    analyze_signal_to_entry_movement,
)


def _row(
    signal_price,
    entry_price,
    pnl,
    outcome,
    partial_fill=False,
):
    return {
        "features": {
            "market_price_at_signal":
                signal_price,
            "entry_price":
                entry_price,
            "entry_partial_fill":
                partial_fill,
        },
        "labels": {
            "realized_pnl_usd": pnl,
            "outcome": outcome,
        },
    }


def test_signal_to_entry_movement_groups_fills():
    rows = [
        _row(
            100.0,
            99.0,
            10.0,
            "win",
        ),
        _row(
            100.0,
            100.0,
            0.0,
            "breakeven",
        ),
        _row(
            100.0,
            102.0,
            -5.0,
            "loss",
        ),
    ]

    result = analyze_signal_to_entry_movement(
        rows
    )

    assert result["total_rows"] == 3
    assert result["available"] == 3
    assert result["missing"] == 0
    assert result["coverage_pct"] == 100.0

    assert result[
        "average_movement_pct"
    ] == pytest.approx(
        (-1.0 + 0.0 + 2.0) / 3.0
    )

    assert result[
        "favorable_fill"
    ]["samples"] == 1
    assert result[
        "favorable_fill"
    ]["winners"] == 1

    assert result[
        "flat_fill"
    ]["samples"] == 1
    assert result[
        "flat_fill"
    ]["breakeven"] == 1

    assert result[
        "adverse_fill"
    ]["samples"] == 1
    assert result[
        "adverse_fill"
    ]["losers"] == 1


def test_signal_to_entry_ignores_missing_prices():
    rows = [
        _row(
            None,
            100.0,
            10.0,
            "win",
        ),
        _row(
            0.0,
            100.0,
            -5.0,
            "loss",
        ),
        _row(
            100.0,
            None,
            -5.0,
            "loss",
        ),
    ]

    result = analyze_signal_to_entry_movement(
        rows
    )

    assert result["total_rows"] == 3
    assert result["available"] == 0
    assert result["missing"] == 3
    assert result["coverage_pct"] == 0.0
    assert result["average_movement_pct"] is None
    assert result["median_movement_pct"] is None


def test_partial_fill_pattern_separates_groups():
    rows = [
        _row(
            100.0,
            101.0,
            20.0,
            "win",
            partial_fill=True,
        ),
        _row(
            100.0,
            101.0,
            -10.0,
            "loss",
            partial_fill=True,
        ),
        _row(
            100.0,
            101.0,
            5.0,
            "win",
            partial_fill=False,
        ),
        _row(
            100.0,
            101.0,
            -2.0,
            "loss",
            partial_fill=None,
        ),
    ]

    result = analyze_partial_fill_pattern(
        rows
    )

    assert result["total_rows"] == 4
    assert result["known"] == 3
    assert result["unknown"] == 1

    assert result[
        "partial_fill"
    ]["samples"] == 2
    assert result[
        "partial_fill"
    ]["winners"] == 1
    assert result[
        "partial_fill"
    ]["losers"] == 1
    assert result[
        "partial_fill"
    ]["win_rate_pct"] == 50.0

    assert result[
        "full_fill"
    ]["samples"] == 1
    assert result[
        "full_fill"
    ]["winners"] == 1


def test_failed_buy_execution_summary():
    records = [
        {
            "side": "buy",
            "success": True,
            "requested_usd": 100.0,
            "latency_ms": 200,
        },
        {
            "side": "buy",
            "success": False,
            "failure_reason":
                "transaction_failed",
            "requested_usd": 100.0,
            "latency_ms": 400,
        },
        {
            "side": "buy",
            "success": False,
            "failure_reason":
                "invalid_liquidity",
            "requested_usd": 80.0,
            "latency_ms": 600,
        },
        {
            "side": "sell",
            "success": False,
            "failure_reason":
                "transaction_failed",
            "requested_usd": 50.0,
            "latency_ms": 900,
        },
    ]

    result = analyze_failed_buy_executions(
        records
    )

    assert result["execution_records"] == 4
    assert result["buy_attempts"] == 3
    assert result["successful_buys"] == 1
    assert result["failed_buys"] == 2

    assert result[
        "failure_rate_pct"
    ] == pytest.approx(
        2 / 3 * 100.0
    )

    assert result["failure_reasons"] == {
        "transaction_failed": 1,
        "invalid_liquidity": 1,
    }

    assert result[
        "failed_average_latency_ms"
    ] == 500.0

    assert result[
        "failed_median_latency_ms"
    ] == 500.0

    assert result[
        "failed_average_requested_usd"
    ] == 90.0

    assert (
        result["token_context_available"]
        is False
    )
    assert (
        result["outcome_linkage_available"]
        is False
    )


def test_failed_buy_analysis_handles_empty_history():
    result = analyze_failed_buy_executions(
        []
    )

    assert result["execution_records"] == 0
    assert result["buy_attempts"] == 0
    assert result["successful_buys"] == 0
    assert result["failed_buys"] == 0
    assert result["failure_rate_pct"] == 0.0
    assert result["failure_reasons"] == {}
    assert (
        result["failed_average_latency_ms"]
        is None
    )
    assert (
        result["failed_median_latency_ms"]
        is None
    )


def test_entry_quality_reports_historical_gap():
    dataset = {
        "schema_version":
            "learning_dataset_v1",
        "rows": [
            _row(
                100.0,
                101.0,
                10.0,
                "win",
            ),
        ],
    }

    result = analyze_entry_quality(
        dataset,
        execution_records=[],
    )

    assert (
        result["analysis_version"]
        == ENTRY_ANALYSIS_VERSION
    )
    assert (
        result["dataset_schema_version"]
        == "learning_dataset_v1"
    )
    assert result["rows_analyzed"] == 1

    rejected = result[
        "pre_execution_rejected_signals"
    ]

    assert rejected["available"] is False
    assert (
        rejected[
            "outcome_linkage_available"
        ]
        is False
    )


def test_entry_analysis_ignores_nonfinite_prices():
    rows = [
        _row(
            float("nan"),
            100.0,
            10.0,
            "win",
        ),
        _row(
            100.0,
            float("inf"),
            -5.0,
            "loss",
        ),
    ]

    result = analyze_signal_to_entry_movement(
        rows
    )

    assert result["available"] == 0
    assert result["missing"] == 2
