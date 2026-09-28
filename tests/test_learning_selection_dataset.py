from copy import deepcopy

import pytest

import python.learning_safeguards as safeguards

from python.learning_safeguards import (
    LEARNING_SELECTION_FEATURES,
    LearningDataSafeguardError,
    build_purged_chronological_split,
)


def _row(
    trade_id,
    opened_at,
    closed_at,
    pnl,
):
    outcome = (
        "win"
        if pnl > 0
        else "loss"
        if pnl < 0
        else "breakeven"
    )

    features = {
        "score": 65,
        "liquidity_at_entry": 20000.0,
        "market_price_at_signal": 1.0,
        "entry_price": 1.01,
        "entry_slippage_pct": 1.0,
        "entry_latency_ms": 500,
        "entry_fees_usd": 0.31,
        "entry_partial_fill": False,
        "volume_at_entry": 50000.0,
        "volume_24h_at_entry": 50000.0,
        "buys_at_entry": 100,
        "sells_at_entry": 80,
        "transactions_at_entry": 180,
        "buy_sell_ratio_at_entry": 1.25,
        "momentum_at_entry": None,
        "token_age_at_entry": None,
    }

    return {
        "schema_version": "learning_dataset_v1",
        "trade_id": trade_id,
        "address": f"address-{trade_id}",
        "symbol": f"T{trade_id}",
        "strategy_version": "strategy_14",
        "opened_at": opened_at,
        "closed_at": closed_at,
        "features": features,
        "execution_outcome": {
            "exit_price": 1.10,
            "exit_slippage_pct": 1.0,
            "exit_latency_ms": 600,
            "exit_fees_usd": 0.30,
            "exit_partial_fill": False,
        },
        "labels": {
            "realized_pnl_usd": pnl,
            "realized_pnl_pct": pnl,
            "exit_reason": (
                "simulated take-profit"
                if pnl > 0
                else "simulated stop-loss"
            ),
            "outcome": outcome,
        },
        "feature_availability": {
            key: value is not None
            for key, value in features.items()
        },
    }


def _dataset():
    rows = [
        _row(
            "a",
            "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:30:00+00:00",
            10.0,
        ),
        _row(
            "b",
            "2026-01-01T01:00:00+00:00",
            "2026-01-01T01:30:00+00:00",
            -5.0,
        ),
        _row(
            "c",
            "2026-01-01T02:00:00+00:00",
            "2026-01-01T02:30:00+00:00",
            4.0,
        ),
        _row(
            "d",
            "2026-01-01T03:00:00+00:00",
            "2026-01-01T03:30:00+00:00",
            -2.0,
        ),
        _row(
            "e",
            "2026-01-01T04:00:00+00:00",
            "2026-01-01T04:30:00+00:00",
            8.0,
        ),
    ]

    return {
        "schema_version": "learning_dataset_v1",
        "rows": rows,
        "metadata": {
            "usable_rows": len(rows),
        },
    }


def _development():
    split = build_purged_chronological_split(
        _dataset(),
        holdout_fraction=0.40,
    )

    return split["development"]


def _holdout():
    split = build_purged_chronological_split(
        _dataset(),
        holdout_fraction=0.40,
    )

    return split["holdout"]


def test_build_selection_dataset_exists():
    assert callable(
        safeguards.build_selection_dataset
    )


def test_selection_dataset_uses_only_development_split():
    development = _development()

    selection = (
        safeguards.build_selection_dataset(
            development
        )
    )

    assert (
        selection["metadata"]["split_role"]
        == "development"
    )
    assert (
        selection["metadata"]["selection_view"]
        is True
    )


def test_holdout_cannot_be_projected_into_selection_dataset():
    with pytest.raises(
        LearningDataSafeguardError
    ):
        safeguards.build_selection_dataset(
            _holdout()
        )


def test_unsplit_dataset_cannot_be_projected():
    raw = _dataset()

    with pytest.raises(
        LearningDataSafeguardError
    ):
        safeguards.build_selection_dataset(
            raw
        )


def test_selection_dataset_removes_execution_outcome():
    selection = (
        safeguards.build_selection_dataset(
            _development()
        )
    )

    for row in selection["rows"]:
        assert "execution_outcome" not in row


def test_selection_dataset_removes_post_signal_execution_features():
    selection = (
        safeguards.build_selection_dataset(
            _development()
        )
    )

    forbidden = {
        "entry_price",
        "entry_slippage_pct",
        "entry_latency_ms",
        "entry_fees_usd",
        "entry_partial_fill",
    }

    for row in selection["rows"]:
        assert set(
            row["features"]
        ).isdisjoint(forbidden)


def test_selection_dataset_features_are_exact_allowlist():
    selection = (
        safeguards.build_selection_dataset(
            _development()
        )
    )

    for row in selection["rows"]:
        assert tuple(
            row["features"]
        ) == LEARNING_SELECTION_FEATURES


def test_outcome_labels_remain_separate_from_features():
    selection = (
        safeguards.build_selection_dataset(
            _development()
        )
    )

    for row in selection["rows"]:
        assert "labels" in row

        assert (
            "realized_pnl_usd"
            in row["labels"]
        )
        assert "outcome" in row["labels"]

        assert (
            "realized_pnl_usd"
            not in row["features"]
        )
        assert (
            "outcome"
            not in row["features"]
        )


def test_selection_dataset_removes_identity_fields_not_needed_for_learning():
    selection = (
        safeguards.build_selection_dataset(
            _development()
        )
    )

    for row in selection["rows"]:
        assert "address" not in row
        assert "symbol" not in row


def test_selection_dataset_preserves_auditable_trade_identity_and_time():
    development = _development()

    selection = (
        safeguards.build_selection_dataset(
            development
        )
    )

    expected = [
        (
            row["trade_id"],
            row["opened_at"],
            row["strategy_version"],
        )
        for row in development["rows"]
    ]

    actual = [
        (
            row["trade_id"],
            row["opened_at"],
            row["strategy_version"],
        )
        for row in selection["rows"]
    ]

    assert actual == expected


def test_selection_dataset_does_not_mutate_source():
    development = _development()
    original = deepcopy(development)

    safeguards.build_selection_dataset(
        development
    )

    assert development == original


def test_selection_dataset_is_deterministic():
    development = _development()

    first = safeguards.build_selection_dataset(
        development
    )
    second = safeguards.build_selection_dataset(
        development
    )

    assert first == second
