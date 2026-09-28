from copy import deepcopy

import pytest

import python.learning_safeguards as safeguards

from python.learning_safeguards import (
    LearningDataSafeguardError,
    build_purged_chronological_split,
)


def _row(
    trade_id,
    opened_at,
    closed_at,
    score,
    pnl,
):
    features = {
        "score": score,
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
            "outcome": (
                "win"
                if pnl > 0
                else "loss"
            ),
        },
        "feature_availability": {
            key: value is not None
            for key, value in features.items()
        },
    }


def _dataset(reverse=False):
    rows = [
        _row(
            "a",
            "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:30:00+00:00",
            60,
            -5.0,
        ),
        _row(
            "b",
            "2026-01-01T01:00:00+00:00",
            "2026-01-01T01:30:00+00:00",
            65,
            4.0,
        ),
        _row(
            "c",
            "2026-01-01T02:00:00+00:00",
            "2026-01-01T02:30:00+00:00",
            70,
            8.0,
        ),
        _row(
            "d",
            "2026-01-01T03:00:00+00:00",
            "2026-01-01T03:30:00+00:00",
            75,
            -2.0,
        ),
        _row(
            "e",
            "2026-01-01T04:00:00+00:00",
            "2026-01-01T04:30:00+00:00",
            80,
            12.0,
        ),
    ]

    if reverse:
        rows.reverse()

    return {
        "schema_version": "learning_dataset_v1",
        "rows": rows,
        "metadata": {
            "usable_rows": len(rows),
        },
    }


def _split(reverse=False):
    return build_purged_chronological_split(
        _dataset(reverse=reverse),
        holdout_fraction=0.40,
    )


def test_dataset_fingerprint_exists():
    assert callable(
        safeguards.fingerprint_learning_dataset
    )


def test_split_integrity_assertion_exists():
    assert callable(
        safeguards.assert_split_integrity
    )


def test_dataset_fingerprint_is_sha256_hex():
    fingerprint = (
        safeguards.fingerprint_learning_dataset(
            _dataset()
        )
    )

    assert isinstance(fingerprint, str)
    assert len(fingerprint) == 64

    int(fingerprint, 16)


def test_dataset_fingerprint_is_deterministic():
    dataset = _dataset()

    first = (
        safeguards.fingerprint_learning_dataset(
            dataset
        )
    )
    second = (
        safeguards.fingerprint_learning_dataset(
            deepcopy(dataset)
        )
    )

    assert first == second


def test_dataset_fingerprint_detects_feature_change():
    dataset = _dataset()

    before = (
        safeguards.fingerprint_learning_dataset(
            dataset
        )
    )

    dataset["rows"][0]["features"][
        "score"
    ] = 80

    after = (
        safeguards.fingerprint_learning_dataset(
            dataset
        )
    )

    assert before != after


def test_dataset_fingerprint_detects_label_change():
    dataset = _dataset()

    before = (
        safeguards.fingerprint_learning_dataset(
            dataset
        )
    )

    dataset["rows"][0]["labels"][
        "realized_pnl_usd"
    ] = 999.0

    after = (
        safeguards.fingerprint_learning_dataset(
            dataset
        )
    )

    assert before != after


def test_split_contains_integrity_fingerprints():
    split = _split()

    fingerprints = split["fingerprints"]

    assert set(fingerprints) == {
        "development",
        "holdout",
        "split",
    }

    for value in fingerprints.values():
        assert isinstance(value, str)
        assert len(value) == 64
        int(value, 16)


def test_split_fingerprints_are_input_order_independent():
    normal = _split()
    reversed_input = _split(reverse=True)

    assert (
        normal["fingerprints"]
        == reversed_input["fingerprints"]
    )


def test_unchanged_split_passes_integrity_check():
    split = _split()

    safeguards.assert_split_integrity(
        split
    )


def test_development_data_tampering_is_detected():
    split = _split()

    split["development"]["rows"][0][
        "features"
    ]["score"] = 5

    with pytest.raises(
        LearningDataSafeguardError
    ):
        safeguards.assert_split_integrity(
            split
        )


def test_holdout_data_tampering_is_detected():
    split = _split()

    split["holdout"]["rows"][0][
        "labels"
    ]["realized_pnl_usd"] = 999.0

    with pytest.raises(
        LearningDataSafeguardError
    ):
        safeguards.assert_split_integrity(
            split
        )


def test_holdout_boundary_tampering_is_detected():
    split = _split()

    split["metadata"][
        "holdout_start"
    ] = "2030-01-01T00:00:00+00:00"

    with pytest.raises(
        LearningDataSafeguardError
    ):
        safeguards.assert_split_integrity(
            split
        )


def test_purge_metadata_tampering_is_detected():
    dataset = _dataset()

    dataset["rows"][1][
        "closed_at"
    ] = "2026-01-01T03:30:00+00:00"

    split = (
        build_purged_chronological_split(
            dataset,
            holdout_fraction=0.40,
        )
    )

    assert split["metadata"][
        "purged_overlap_rows"
    ] == 1

    split["metadata"][
        "purged_trade_ids"
    ] = []

    with pytest.raises(
        LearningDataSafeguardError
    ):
        safeguards.assert_split_integrity(
            split
        )


def test_expected_split_fingerprint_can_be_pinned():
    split = _split()

    expected = split[
        "fingerprints"
    ]["split"]

    safeguards.assert_split_integrity(
        split,
        expected_split_fingerprint=expected,
    )


def test_wrong_pinned_split_fingerprint_is_rejected():
    split = _split()

    wrong = "0" * 64

    with pytest.raises(
        LearningDataSafeguardError
    ):
        safeguards.assert_split_integrity(
            split,
            expected_split_fingerprint=wrong,
        )
