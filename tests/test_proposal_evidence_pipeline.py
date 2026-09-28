from copy import deepcopy

import pytest

from python import proposal_evidence
from python.learning_safeguards import (
    LearningDataSafeguardError,
)


def test_pipeline_uses_only_verified_development_data(
    monkeypatch,
):
    calls = []

    closed_trades = [
        {
            "trade_id": "trade-001",
        },
    ]

    raw_dataset = {
        "kind": "raw",
    }

    development = {
        "kind": "development",
    }

    holdout = {
        "kind": "holdout",
    }

    split = {
        "development": development,
        "holdout": holdout,
    }

    selection = {
        "kind": "selection",
    }

    def fake_build_learning_dataset(trades):
        calls.append(
            ("build_learning_dataset", trades)
        )
        return raw_dataset

    def fake_build_split(dataset):
        calls.append(
            (
                "build_purged_chronological_split",
                dataset,
            )
        )
        return split

    def fake_assert_integrity(value):
        calls.append(
            ("assert_split_integrity", value)
        )

    def fake_build_selection(dataset):
        calls.append(
            ("build_selection_dataset", dataset)
        )
        return selection

    monkeypatch.setattr(
        proposal_evidence,
        "build_learning_dataset",
        fake_build_learning_dataset,
        raising=False,
    )

    monkeypatch.setattr(
        proposal_evidence,
        "build_purged_chronological_split",
        fake_build_split,
        raising=False,
    )

    monkeypatch.setattr(
        proposal_evidence,
        "assert_split_integrity",
        fake_assert_integrity,
        raising=False,
    )

    monkeypatch.setattr(
        proposal_evidence,
        "build_selection_dataset",
        fake_build_selection,
        raising=False,
    )

    result = (
        proposal_evidence
        .build_proposal_selection_dataset(
            closed_trades
        )
    )

    assert isinstance(
        result,
        proposal_evidence.ProposalSelectionDataset,
    )

    assert result == selection
    assert result is not selection

    assert (
        proposal_evidence
        .proposal_selection_provenance_is_valid(
            result
        )
        is True
    )

    assert calls == [
        (
            "build_learning_dataset",
            closed_trades,
        ),
        (
            "build_purged_chronological_split",
            raw_dataset,
        ),
        (
            "assert_split_integrity",
            split,
        ),
        (
            "build_selection_dataset",
            development,
        ),
    ]

    assert holdout not in [
        call[1]
        for call in calls
        if call[0]
        == "build_selection_dataset"
    ]


def test_pipeline_fails_closed_before_selection_on_bad_split(
    monkeypatch,
):
    selection_called = False

    monkeypatch.setattr(
        proposal_evidence,
        "build_learning_dataset",
        lambda trades: {
            "kind": "raw",
        },
        raising=False,
    )

    monkeypatch.setattr(
        proposal_evidence,
        "build_purged_chronological_split",
        lambda dataset: {
            "development": {
                "kind": "development",
            },
            "holdout": {
                "kind": "holdout",
            },
        },
        raising=False,
    )

    def fake_assert_integrity(split):
        raise LearningDataSafeguardError(
            "tampered split"
        )

    monkeypatch.setattr(
        proposal_evidence,
        "assert_split_integrity",
        fake_assert_integrity,
        raising=False,
    )

    def fake_build_selection(dataset):
        nonlocal selection_called
        selection_called = True

        return {
            "kind": "selection",
        }

    monkeypatch.setattr(
        proposal_evidence,
        "build_selection_dataset",
        fake_build_selection,
        raising=False,
    )

    with pytest.raises(
        LearningDataSafeguardError,
        match="tampered split",
    ):
        (
            proposal_evidence
            .build_proposal_selection_dataset(
                []
            )
        )

    assert selection_called is False


def test_pipeline_does_not_mutate_closed_trades(
    monkeypatch,
):
    closed_trades = [
        {
            "trade_id": "trade-001",
            "nested": {
                "value": 10,
            },
        },
    ]

    before = deepcopy(
        closed_trades
    )

    monkeypatch.setattr(
        proposal_evidence,
        "build_learning_dataset",
        lambda trades: {
            "kind": "raw",
        },
        raising=False,
    )

    monkeypatch.setattr(
        proposal_evidence,
        "build_purged_chronological_split",
        lambda dataset: {
            "development": {
                "kind": "development",
            },
            "holdout": {
                "kind": "holdout",
            },
        },
        raising=False,
    )

    monkeypatch.setattr(
        proposal_evidence,
        "assert_split_integrity",
        lambda split: None,
        raising=False,
    )

    monkeypatch.setattr(
        proposal_evidence,
        "build_selection_dataset",
        lambda dataset: {
            "kind": "selection",
        },
        raising=False,
    )

    (
        proposal_evidence
        .build_proposal_selection_dataset(
            closed_trades
        )
    )

    assert closed_trades == before


def test_protected_pipeline_rejects_non_list_closed_trades():
    with pytest.raises(
        proposal_evidence.LearningDataSafeguardError
    ):
        (
            proposal_evidence
            .build_proposal_selection_dataset(
                {
                    "not": "a list",
                }
            )
        )


def test_protected_pipeline_rejects_non_dict_trade():
    malformed = [
        {
            "status": "closed",
        },
        "corrupted-trade",
    ]

    with pytest.raises(
        proposal_evidence.LearningDataSafeguardError
    ):
        (
            proposal_evidence
            .build_proposal_selection_dataset(
                malformed
            )
        )
