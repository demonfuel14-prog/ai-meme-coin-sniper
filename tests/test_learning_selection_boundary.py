from copy import deepcopy

import pytest

import python.learning_safeguards as safeguards

from python.learning_safeguards import (
    LEARNING_SELECTION_FEATURES,
    LearningDataSafeguardError,
    assert_dataset_selection_eligible,
    build_purged_chronological_split,
    validate_learning_row_for_selection,
)


POST_SIGNAL_ENTRY_EXECUTION_FIELDS = (
    "entry_price",
    "entry_slippage_pct",
    "entry_latency_ms",
    "entry_fees_usd",
    "entry_partial_fill",
)


def _row(
    trade_id,
    opened_at,
    closed_at,
):
    features = {
        "score": 65,
        "liquidity_at_entry": 20000.0,
        "market_price_at_signal": 1.0,

        # These are valid descriptive fields,
        # but must never reach strategy selection.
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
            "exit_price": 1.1,
            "exit_slippage_pct": 1.0,
            "exit_latency_ms": 600,
            "exit_fees_usd": 0.30,
            "exit_partial_fill": False,
        },
        "labels": {
            "realized_pnl_usd": 10.0,
            "realized_pnl_pct": 10.0,
            "exit_reason": "simulated take-profit",
            "outcome": "win",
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
        ),
        _row(
            "b",
            "2026-01-01T01:00:00+00:00",
            "2026-01-01T01:30:00+00:00",
        ),
        _row(
            "c",
            "2026-01-01T02:00:00+00:00",
            "2026-01-01T02:30:00+00:00",
        ),
        _row(
            "d",
            "2026-01-01T03:00:00+00:00",
            "2026-01-01T03:30:00+00:00",
        ),
        _row(
            "e",
            "2026-01-01T04:00:00+00:00",
            "2026-01-01T04:30:00+00:00",
        ),
    ]

    return {
        "schema_version": "learning_dataset_v1",
        "rows": rows,
        "metadata": {
            "usable_rows": len(rows),
        },
    }


def test_selection_allowlist_excludes_post_signal_execution_fields():
    for field in POST_SIGNAL_ENTRY_EXECUTION_FIELDS:
        assert field not in LEARNING_SELECTION_FEATURES


def test_descriptive_entry_execution_fields_remain_valid_in_dataset():
    row = _dataset()["rows"][0]
    original = deepcopy(row)

    validate_learning_row_for_selection(row)

    assert row == original


@pytest.mark.parametrize(
    "field",
    POST_SIGNAL_ENTRY_EXECUTION_FIELDS,
)
def test_selection_projection_excludes_post_signal_execution_field(
    field,
):
    row = _dataset()["rows"][0]
    original = deepcopy(row)

    selected = (
        safeguards.selection_features_from_row(
            row
        )
    )

    assert field in row["features"]
    assert field not in selected
    assert row == original


def test_selection_projection_contains_only_allowlisted_features():
    row = _dataset()["rows"][0]

    selected = (
        safeguards.selection_features_from_row(
            row
        )
    )

    assert tuple(selected) == (
        LEARNING_SELECTION_FEATURES
    )

    assert set(selected).isdisjoint(
        {
            "realized_pnl_usd",
            "realized_pnl_pct",
            "exit_reason",
            "outcome",
            "exit_price",
            "exit_slippage_pct",
            "exit_latency_ms",
            "exit_fees_usd",
            "exit_partial_fill",
        }
    )


def test_holdout_role_cannot_be_bypassed_by_flipping_flag():
    split = build_purged_chronological_split(
        _dataset(),
        holdout_fraction=0.40,
    )

    holdout = deepcopy(
        split["holdout"]
    )

    holdout["metadata"][
        "selection_eligible"
    ] = True

    assert (
        holdout["metadata"]["split_role"]
        == "holdout"
    )

    with pytest.raises(
        LearningDataSafeguardError
    ):
        assert_dataset_selection_eligible(
            holdout
        )


def test_unsplit_dataset_cannot_claim_selection_eligibility():
    dataset = _dataset()

    dataset["metadata"][
        "selection_eligible"
    ] = True

    assert "split_role" not in dataset["metadata"]

    with pytest.raises(
        LearningDataSafeguardError
    ):
        assert_dataset_selection_eligible(
            dataset
        )


def test_development_split_remains_selection_eligible():
    split = build_purged_chronological_split(
        _dataset(),
        holdout_fraction=0.40,
    )

    assert_dataset_selection_eligible(
        split["development"]
    )

    assert (
        split["development"]["metadata"][
            "split_role"
        ]
        == "development"
    )
