import pytest

from python.learning_dataset import (
    DATASET_SCHEMA_VERSION,
    build_learning_dataset,
    build_learning_row,
)


def _trade(
    trade_id="trade-1",
    status="closed",
    pnl=10.0,
):
    return {
        "entry_execution_id": trade_id,
        "address": "token-address",
        "symbol": "TEST",
        "strategy_version": "strategy_14",
        "status": status,
        "score": 80,
        "liquidity_at_entry": 25_000.0,
        "market_price_at_signal": 0.001,
        "entry_price": 0.00101,
        "entry_slippage_pct": 0.01,
        "entry_latency_ms": 500,
        "entry_fees_usd": 0.31,
        "entry_partial_fill": False,
        "exit_price": 0.0012,
        "exit_slippage_pct": 0.01,
        "exit_latency_ms": 600,
        "exit_fees_usd": 0.30,
        "exit_partial_fill": False,
        "realized_pnl_usd": pnl,
        "realized_pnl_pct": pnl,
        "exit_reason": "test exit",
        "opened_at": "2026-01-01T00:00:00+00:00",
        "closed_at": "2026-01-01T00:01:00+00:00",
    }


def test_build_learning_row_preserves_missing_features():
    row = build_learning_row(_trade())

    assert row["schema_version"] == DATASET_SCHEMA_VERSION

    assert row["features"]["volume_at_entry"] is None
    assert row["features"]["buys_at_entry"] is None
    assert row["features"]["momentum_at_entry"] is None
    assert row["features"]["token_age_at_entry"] is None

    assert row["feature_availability"]["volume_at_entry"] is False
    assert row["feature_availability"]["buys_at_entry"] is False
    assert row["feature_availability"]["momentum_at_entry"] is False
    assert row["feature_availability"]["token_age_at_entry"] is False


def test_build_learning_row_preserves_zero_as_available():
    trade = _trade()
    trade["volume_at_entry"] = 0.0
    trade["buys_at_entry"] = 0

    row = build_learning_row(trade)

    assert row["features"]["volume_at_entry"] == 0.0
    assert row["features"]["buys_at_entry"] == 0
    assert row["feature_availability"]["volume_at_entry"] is True
    assert row["feature_availability"]["buys_at_entry"] is True


def test_outcome_labels():
    assert build_learning_row(_trade(pnl=5.0))["labels"]["outcome"] == "win"
    assert build_learning_row(_trade(pnl=-5.0))["labels"]["outcome"] == "loss"
    assert build_learning_row(_trade(pnl=0.0))["labels"]["outcome"] == "breakeven"


def test_dataset_skips_non_closed_trades():
    dataset = build_learning_dataset(
        [
            _trade("closed-1", "closed"),
            _trade("open-1", "open"),
        ]
    )

    assert dataset["metadata"]["input_trades"] == 2
    assert dataset["metadata"]["usable_rows"] == 1
    assert dataset["metadata"]["skipped_non_closed"] == 1


def test_dataset_rejects_duplicate_trade_ids():
    dataset = build_learning_dataset(
        [
            _trade("duplicate"),
            _trade("duplicate"),
        ]
    )

    assert dataset["metadata"]["input_trades"] == 2
    assert dataset["metadata"]["usable_rows"] == 1
    assert dataset["metadata"]["duplicate_trade_ids"] == 1


def test_feature_coverage_distinguishes_missing_from_zero():
    first = _trade("trade-1")
    second = _trade("trade-2")

    first["volume_at_entry"] = 0.0

    dataset = build_learning_dataset([first, second])

    coverage = dataset["metadata"]["feature_coverage"][
        "volume_at_entry"
    ]

    assert coverage["available"] == 1
    assert coverage["missing"] == 1
    assert coverage["coverage_pct"] == 50.0

def test_normalizes_historical_partial_exit_pnl_pct():
    trade = _trade(
        trade_id="cassie-style-trade",
        pnl=-10.38,
    )

    # Historical records can contain a wildly incorrect
    # percentage because invested_usd was reduced after
    # partial exits.
    trade["realized_pnl_pct"] = -92661.0

    # Original lifecycle cost basis:
    # $100.00 filled + $0.31 entry fees = $100.31.
    trade["entry_filled_usd"] = 100.0
    trade["entry_fees_usd"] = 0.31

    row = build_learning_row(trade)

    expected_pct = (
        -10.38
        / 100.31
        * 100.0
    )

    assert row["labels"][
        "realized_pnl_pct"
    ] == pytest.approx(expected_pct)

    # Building the Learning Dataset must normalize in
    # memory without rewriting historical trade data.
    assert trade["realized_pnl_pct"] == -92661.0