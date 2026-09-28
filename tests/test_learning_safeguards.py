from copy import deepcopy

import pytest

from python.learning_dataset import (
    CORE_FEATURES,
    EXECUTION_OUTCOME_FEATURES,
    LABEL_FIELDS,
    OPTIONAL_MARKET_FEATURES,
)
from python.learning_safeguards import (
    LEARNING_SELECTION_FEATURES,
    LearningDataSafeguardError,
    assert_dataset_selection_eligible,
    build_purged_chronological_split,
    validate_learning_row_for_selection,
)


def _row(
    trade_id,
    opened_at,
    closed_at,
    *,
    features=None,
):
    if features is None:
        features = {
            "score": 65,
            "liquidity_at_entry": 20000.0,
            "volume_24h_at_entry": 50000.0,
        }

    return {
        "schema_version": "learning_dataset_v1",
        "trade_id": trade_id,
        "address": f"address-{trade_id}",
        "symbol": f"T{trade_id}",
        "strategy_version": "strategy_14",
        "opened_at": opened_at,
        "closed_at": closed_at,
        "features": dict(features),
        "execution_outcome": {
            "exit_price": 1.1,
            "exit_slippage_pct": 1.0,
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


def _dataset(rows):
    return {
        "schema_version": "learning_dataset_v1",
        "rows": rows,
        "metadata": {
            "usable_rows": len(rows),
        },
    }


def _normal_rows():
    return [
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


def test_selection_feature_allowlist_is_entry_time_only():
    post_signal_execution_fields = {
        "entry_price",
        "entry_slippage_pct",
        "entry_latency_ms",
        "entry_fees_usd",
        "entry_partial_fill",
    }

    expected = tuple(
        field
        for field in dict.fromkeys(
            [
                *CORE_FEATURES,
                *OPTIONAL_MARKET_FEATURES,
            ]
        )
        if field not in post_signal_execution_fields
    )

    assert LEARNING_SELECTION_FEATURES == expected

    forbidden = set(
        EXECUTION_OUTCOME_FEATURES
    ) | set(
        LABEL_FIELDS
    ) | {
        "outcome",
    }

    assert not (
        set(LEARNING_SELECTION_FEATURES)
        & forbidden
    )


def test_safe_learning_row_passes_validation_without_mutation():
    row = _normal_rows()[0]
    original = deepcopy(row)

    validate_learning_row_for_selection(row)

    assert row == original


def test_realized_pnl_cannot_become_selection_feature():
    row = _normal_rows()[0]
    row["features"]["realized_pnl_usd"] = 10.0

    with pytest.raises(
        LearningDataSafeguardError
    ):
        validate_learning_row_for_selection(row)


def test_exit_execution_data_cannot_become_selection_feature():
    row = _normal_rows()[0]
    row["features"]["exit_price"] = 1.2

    with pytest.raises(
        LearningDataSafeguardError
    ):
        validate_learning_row_for_selection(row)


def test_unknown_feature_is_rejected_from_selection():
    row = _normal_rows()[0]
    row["features"]["future_magic_feature"] = 999

    with pytest.raises(
        LearningDataSafeguardError
    ):
        validate_learning_row_for_selection(row)


def test_chronological_split_keeps_future_holdout():
    split = build_purged_chronological_split(
        _dataset(_normal_rows()),
        holdout_fraction=0.40,
    )

    development_ids = [
        row["trade_id"]
        for row in split["development"]["rows"]
    ]
    holdout_ids = [
        row["trade_id"]
        for row in split["holdout"]["rows"]
    ]

    assert development_ids == [
        "a",
        "b",
        "c",
    ]
    assert holdout_ids == [
        "d",
        "e",
    ]

    assert (
        split["metadata"]["holdout_start"]
        == "2026-01-01T03:00:00+00:00"
    )

    assert (
        split["metadata"]["purged_overlap_rows"]
        == 0
    )


def test_trade_crossing_holdout_boundary_is_purged():
    rows = _normal_rows()

    rows[1]["closed_at"] = (
        "2026-01-01T03:30:00+00:00"
    )

    split = build_purged_chronological_split(
        _dataset(rows),
        holdout_fraction=0.40,
    )

    development_ids = {
        row["trade_id"]
        for row in split["development"]["rows"]
    }
    holdout_ids = {
        row["trade_id"]
        for row in split["holdout"]["rows"]
    }

    assert development_ids == {
        "a",
        "c",
    }
    assert holdout_ids == {
        "d",
        "e",
    }

    assert (
        split["metadata"]["purged_overlap_rows"]
        == 1
    )


def test_split_is_deterministic_when_input_order_changes():
    rows = _normal_rows()

    forward = build_purged_chronological_split(
        _dataset(rows),
        holdout_fraction=0.40,
    )

    reverse = build_purged_chronological_split(
        _dataset(list(reversed(rows))),
        holdout_fraction=0.40,
    )

    forward_development = [
        row["trade_id"]
        for row in forward["development"]["rows"]
    ]
    reverse_development = [
        row["trade_id"]
        for row in reverse["development"]["rows"]
    ]

    forward_holdout = [
        row["trade_id"]
        for row in forward["holdout"]["rows"]
    ]
    reverse_holdout = [
        row["trade_id"]
        for row in reverse["holdout"]["rows"]
    ]

    assert (
        forward_development
        == reverse_development
    )
    assert forward_holdout == reverse_holdout


def test_invalid_timestamps_are_rejected():
    rows = _normal_rows()
    rows[0]["opened_at"] = "not-a-timestamp"

    with pytest.raises(
        LearningDataSafeguardError
    ):
        build_purged_chronological_split(
            _dataset(rows),
            holdout_fraction=0.40,
        )


def test_duplicate_trade_ids_are_rejected():
    rows = _normal_rows()
    rows[1]["trade_id"] = rows[0]["trade_id"]

    with pytest.raises(
        LearningDataSafeguardError
    ):
        build_purged_chronological_split(
            _dataset(rows),
            holdout_fraction=0.40,
        )


def test_holdout_is_not_selection_eligible():
    split = build_purged_chronological_split(
        _dataset(_normal_rows()),
        holdout_fraction=0.40,
    )

    assert_dataset_selection_eligible(
        split["development"]
    )

    with pytest.raises(
        LearningDataSafeguardError
    ):
        assert_dataset_selection_eligible(
            split["holdout"]
        )

    assert (
        split["development"]["metadata"][
            "selection_eligible"
        ]
        is True
    )

    assert (
        split["holdout"]["metadata"][
            "selection_eligible"
        ]
        is False
    )
