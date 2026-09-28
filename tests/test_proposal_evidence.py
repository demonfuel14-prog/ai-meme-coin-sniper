from copy import deepcopy
import math

import pytest

from python.learning_safeguards import (
    LearningDataSafeguardError,
    fingerprint_learning_dataset,
)
from python.proposal_evidence import (
    MIN_CHAMPION_DEVELOPMENT_ROWS,
    MIN_LOSS_ROWS,
    MIN_USABLE_OUTCOME_ROWS,
    MIN_WIN_ROWS,
    PROPOSAL_EVIDENCE_VERSION,
    assess_proposal_evidence,
)


CHAMPION_VERSION = "strategy_14"


def _row(
    index,
    outcome,
    strategy_version=CHAMPION_VERSION,
):
    pnl_by_outcome = {
        "win": 10.0,
        "loss": -8.0,
        "breakeven": 0.0,
        "unknown": None,
    }

    return {
        "schema_version": "learning_dataset_v1",
        "trade_id": f"trade-{index:03d}",
        "strategy_version": strategy_version,
        "opened_at": (
            f"2026-01-{(index % 28) + 1:02d}"
            "T00:00:00+00:00"
        ),
        "features": {
            "score": 70,
            "liquidity_at_entry": 10000.0,
            "market_price_at_signal": 0.001,
            "volume_at_entry": 5000.0,
        },
        "labels": {
            "realized_pnl_usd": (
                pnl_by_outcome[outcome]
            ),
            "realized_pnl_pct": (
                10.0
                if outcome == "win"
                else -8.0
                if outcome == "loss"
                else 0.0
            ),
            "exit_reason": (
                "take_profit"
                if outcome == "win"
                else "stop_loss"
                if outcome == "loss"
                else "manual"
            ),
            "outcome": outcome,
        },
        "feature_availability": {
            "score": True,
            "liquidity_at_entry": True,
            "market_price_at_signal": True,
            "volume_at_entry": True,
        },
    }


def _selection_dataset(
    wins=10,
    losses=10,
    breakevens=5,
    strategy_version=CHAMPION_VERSION,
):
    rows = []
    index = 0

    for outcome, count in (
        ("win", wins),
        ("loss", losses),
        ("breakeven", breakevens),
    ):
        for _ in range(count):
            rows.append(
                _row(
                    index,
                    outcome,
                    strategy_version,
                )
            )
            index += 1

    return {
        "schema_version": "learning_dataset_v1",
        "rows": rows,
        "metadata": {
            "split_role": "development",
            "selection_eligible": True,
            "selection_view": True,
            "rows": len(rows),
            "source_rows": len(rows),
            "holdout_start": (
                "2026-02-01T00:00:00+00:00"
            ),
        },
    }


def test_evidence_contract_constants():
    assert (
        PROPOSAL_EVIDENCE_VERSION
        == "proposal_evidence_v1"
    )
    assert MIN_CHAMPION_DEVELOPMENT_ROWS == 25
    assert MIN_USABLE_OUTCOME_ROWS == 25
    assert MIN_WIN_ROWS == 5
    assert MIN_LOSS_ROWS == 5


def test_ready_with_minimum_current_champion_evidence():
    dataset = _selection_dataset()

    result = assess_proposal_evidence(
        dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert result["version"] == (
        PROPOSAL_EVIDENCE_VERSION
    )
    assert result["ready"] is True
    assert result["development_rows"] == 25
    assert result["champion_rows"] == 25
    assert result["usable_outcome_rows"] == 25
    assert result["wins"] == 10
    assert result["losses"] == 10
    assert result["breakevens"] == 5
    assert result["invalid_outcome_rows"] == 0
    assert result["blocking_reasons"] == []


def test_not_ready_below_minimum_champion_rows():
    dataset = _selection_dataset(
        wins=10,
        losses=10,
        breakevens=4,
    )

    result = assess_proposal_evidence(
        dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert result["ready"] is False
    assert result["champion_rows"] == 24

    assert (
        "minimum_champion_development_rows"
        in result["blocking_reasons"]
    )


def test_other_strategy_rows_do_not_satisfy_minimum():
    dataset = _selection_dataset(
        wins=10,
        losses=10,
        breakevens=4,
    )

    dataset["rows"].append(
        _row(
            999,
            "win",
            strategy_version="strategy_13",
        )
    )

    dataset["metadata"]["rows"] = 25
    dataset["metadata"]["source_rows"] = 25

    result = assess_proposal_evidence(
        dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert result["development_rows"] == 25
    assert result["champion_rows"] == 24
    assert result["ready"] is False


def test_requires_minimum_wins():
    dataset = _selection_dataset(
        wins=4,
        losses=16,
        breakevens=5,
    )

    result = assess_proposal_evidence(
        dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert result["ready"] is False
    assert result["wins"] == 4

    assert (
        "minimum_win_rows"
        in result["blocking_reasons"]
    )


def test_requires_minimum_losses():
    dataset = _selection_dataset(
        wins=16,
        losses=4,
        breakevens=5,
    )

    result = assess_proposal_evidence(
        dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert result["ready"] is False
    assert result["losses"] == 4

    assert (
        "minimum_loss_rows"
        in result["blocking_reasons"]
    )


def test_invalid_outcome_does_not_count_as_evidence():
    dataset = _selection_dataset()

    dataset["rows"][0]["labels"][
        "outcome"
    ] = "unknown"

    dataset["rows"][0]["labels"][
        "realized_pnl_usd"
    ] = None

    result = assess_proposal_evidence(
        dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert result["champion_rows"] == 25
    assert result["usable_outcome_rows"] == 24
    assert result["invalid_outcome_rows"] == 1
    assert result["ready"] is False

    assert (
        "minimum_usable_outcome_rows"
        in result["blocking_reasons"]
    )


def test_inconsistent_outcome_label_is_not_usable():
    dataset = _selection_dataset()

    dataset["rows"][0]["labels"][
        "outcome"
    ] = "loss"

    dataset["rows"][0]["labels"][
        "realized_pnl_usd"
    ] = 10.0

    result = assess_proposal_evidence(
        dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert result["usable_outcome_rows"] == 24
    assert result["invalid_outcome_rows"] == 1
    assert result["ready"] is False


def test_nonfinite_pnl_is_not_usable_evidence():
    dataset = _selection_dataset()

    dataset["rows"][0]["labels"][
        "outcome"
    ] = "breakeven"

    dataset["rows"][0]["labels"][
        "realized_pnl_usd"
    ] = float("nan")

    assert not math.isfinite(
        dataset["rows"][0]["labels"][
            "realized_pnl_usd"
        ]
    )

    result = assess_proposal_evidence(
        dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert result["usable_outcome_rows"] == 24
    assert result["invalid_outcome_rows"] == 1
    assert result["ready"] is False


def test_holdout_dataset_is_rejected():
    dataset = _selection_dataset()

    dataset["metadata"][
        "split_role"
    ] = "holdout"

    dataset["metadata"][
        "selection_eligible"
    ] = False

    with pytest.raises(
        LearningDataSafeguardError
    ):
        assess_proposal_evidence(
            dataset,
            champion_version=CHAMPION_VERSION,
        )


def test_raw_development_dataset_is_rejected():
    dataset = _selection_dataset()

    dataset["metadata"][
        "selection_view"
    ] = False

    with pytest.raises(
        LearningDataSafeguardError
    ):
        assess_proposal_evidence(
            dataset,
            champion_version=CHAMPION_VERSION,
        )


def test_evidence_is_bound_to_dataset_fingerprint():
    dataset = _selection_dataset()

    result = assess_proposal_evidence(
        dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert (
        result[
            "selection_dataset_fingerprint"
        ]
        == fingerprint_learning_dataset(
            dataset
        )
    )


def test_evidence_assessment_does_not_mutate_dataset():
    dataset = _selection_dataset()
    before = deepcopy(dataset)

    assess_proposal_evidence(
        dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert dataset == before

# STEP 13D ? adversarial selection-view integrity tests


def test_duplicate_trade_ids_are_rejected():
    dataset = _selection_dataset()

    dataset["rows"][1]["trade_id"] = (
        dataset["rows"][0]["trade_id"]
    )

    with pytest.raises(
        LearningDataSafeguardError
    ):
        assess_proposal_evidence(
            dataset,
            champion_version=CHAMPION_VERSION,
        )


def test_blank_trade_id_is_rejected():
    dataset = _selection_dataset()

    dataset["rows"][0]["trade_id"] = "   "

    with pytest.raises(
        LearningDataSafeguardError
    ):
        assess_proposal_evidence(
            dataset,
            champion_version=CHAMPION_VERSION,
        )


def test_metadata_row_count_must_match_rows():
    dataset = _selection_dataset()

    dataset["metadata"]["rows"] = 999

    with pytest.raises(
        LearningDataSafeguardError
    ):
        assess_proposal_evidence(
            dataset,
            champion_version=CHAMPION_VERSION,
        )


def test_metadata_source_rows_must_match_rows():
    dataset = _selection_dataset()

    dataset["metadata"]["source_rows"] = 999

    with pytest.raises(
        LearningDataSafeguardError
    ):
        assess_proposal_evidence(
            dataset,
            champion_version=CHAMPION_VERSION,
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("entry_price", 0.0011),
        ("entry_slippage_pct", 1.0),
        ("entry_latency_ms", 50.0),
        ("entry_fees_usd", 0.01),
        ("entry_partial_fill", False),
    ],
)
def test_post_signal_entry_fields_cannot_be_reintroduced(
    field,
    value,
):
    dataset = _selection_dataset()

    dataset["rows"][0]["features"][
        field
    ] = value

    with pytest.raises(
        LearningDataSafeguardError
    ):
        assess_proposal_evidence(
            dataset,
            champion_version=CHAMPION_VERSION,
        )


@pytest.mark.parametrize(
    "field,value",
    [
        (
            "execution_outcome",
            {
                "exit_price": 0.002,
            },
        ),
        (
            "address",
            "token-address",
        ),
        (
            "symbol",
            "TOKEN",
        ),
        (
            "closed_at",
            "2026-01-31T00:00:00+00:00",
        ),
    ],
)
def test_removed_selection_view_fields_cannot_be_reintroduced(
    field,
    value,
):
    dataset = _selection_dataset()

    dataset["rows"][0][field] = value

    with pytest.raises(
        LearningDataSafeguardError
    ):
        assess_proposal_evidence(
            dataset,
            champion_version=CHAMPION_VERSION,
        )
