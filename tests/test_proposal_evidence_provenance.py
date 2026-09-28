from copy import deepcopy

import pytest

from python import strategy_proposals
from python.learning_dataset import (
    CORE_FEATURES,
    OPTIONAL_MARKET_FEATURES,
    DATASET_SCHEMA_VERSION,
)
from python.learning_safeguards import (
    build_selection_dataset,
)
from python.proposal_evidence import (
    assess_proposal_evidence,
)


CHAMPION_VERSION = "strategy_14"

CURRENT_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def _hand_built_development_dataset():
    """Build data that looks valid but never passed the protected split."""

    rows = []

    # Enough evidence to pass all Step 13 minimums:
    # 5 wins + 20 losses = 25 usable rows.
    pnls = (
        [1.0] * 5
        + [-1.0] * 20
    )

    all_features = (
        CORE_FEATURES
        + OPTIONAL_MARKET_FEATURES
    )

    for index, pnl in enumerate(
        pnls,
        start=1,
    ):
        features = {
            field: None
            for field in all_features
        }

        availability = {
            field: False
            for field in all_features
        }

        outcome = (
            "win"
            if pnl > 0.0
            else "loss"
        )

        rows.append(
            {
                "schema_version": (
                    DATASET_SCHEMA_VERSION
                ),
                "trade_id": (
                    f"hand-built-{index}"
                ),
                "address": (
                    f"address-{index}"
                ),
                "symbol": "TEST",
                "strategy_version": (
                    CHAMPION_VERSION
                ),
                "opened_at": (
                    "2026-01-01T00:00:00+00:00"
                ),
                "closed_at": (
                    "2026-01-01T00:01:00+00:00"
                ),
                "features": features,
                "execution_outcome": {},
                "labels": {
                    "realized_pnl_usd": pnl,
                    "realized_pnl_pct": pnl,
                    "exit_reason": "test",
                    "outcome": outcome,
                },
                "feature_availability": (
                    availability
                ),
            }
        )

    return {
        "schema_version": (
            DATASET_SCHEMA_VERSION
        ),
        "rows": rows,
        "metadata": {
            "split_role": "development",
            "selection_eligible": True,
            "rows": len(rows),
            "source_rows": len(rows),
        },
    }


def test_hand_built_selection_view_cannot_authorize_proposal(
    monkeypatch,
):
    """A sanitized-looking dict is not proof of split provenance."""

    raw_development = (
        _hand_built_development_dataset()
    )

    raw_before = deepcopy(
        raw_development
    )

    # This public Step 12 sanitizer can produce a
    # structurally valid selection view, but the input
    # above never came from the protected chronological
    # split + integrity pipeline.
    selection_dataset = (
        build_selection_dataset(
            raw_development
        )
    )

    assert (
        raw_development
        == raw_before
    )

    # Demonstrate that the dataset is otherwise valid
    # enough to satisfy the Step 13 evidence rules.
    evidence = assess_proposal_evidence(
        selection_dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert evidence["ready"] is True
    assert evidence["champion_rows"] == 25
    assert evidence["usable_outcome_rows"] == 25
    assert evidence["wins"] == 5
    assert evidence["losses"] == 20

    saved = []

    monkeypatch.setattr(
        strategy_proposals,
        "active_proposal_exists",
        lambda *args, **kwargs: False,
    )

    def fake_save_proposal(proposal):
        saved.append(proposal)
        return True

    monkeypatch.setattr(
        strategy_proposals,
        "save_proposal",
        fake_save_proposal,
    )

    proposal = (
        strategy_proposals.propose_strategy(
            champion_version=(
                CHAMPION_VERSION
            ),
            current_parameters=(
                CURRENT_PARAMETERS
            ),
            paper_summary={},
            selection_dataset=(
                selection_dataset
            ),
        )
    )

    # This is the new provenance requirement:
    # structural validity alone must NOT authorize
    # proposal generation.
    assert proposal is None
    assert saved == []


def test_post_build_mutation_invalidates_provenance(
    monkeypatch,
):
    """Protected data must fail closed after construction-time mutation."""

    from python import proposal_evidence

    raw_dataset = {
        "kind": "raw",
    }

    development = {
        "kind": "development",
    }

    split = {
        "development": development,
        "holdout": {
            "kind": "holdout",
        },
    }

    sanitized_selection = {
        "kind": "selection",
        "nested": {
            "value": 1,
        },
    }

    monkeypatch.setattr(
        proposal_evidence,
        "build_learning_dataset",
        lambda trades: raw_dataset,
    )

    monkeypatch.setattr(
        proposal_evidence,
        "build_purged_chronological_split",
        lambda dataset: split,
    )

    monkeypatch.setattr(
        proposal_evidence,
        "assert_split_integrity",
        lambda value: None,
    )

    monkeypatch.setattr(
        proposal_evidence,
        "build_selection_dataset",
        lambda dataset: sanitized_selection,
    )

    protected = (
        proposal_evidence
        .build_proposal_selection_dataset(
            [
                {
                    "trade_id": "test",
                },
            ]
        )
    )

    assert isinstance(
        protected,
        proposal_evidence.ProposalSelectionDataset,
    )

    assert (
        proposal_evidence
        .proposal_selection_provenance_is_valid(
            protected
        )
        is True
    )

    # Mutate nested content after the protected
    # wrapper and its fingerprint were created.
    protected["nested"]["value"] = 2

    assert (
        proposal_evidence
        .proposal_selection_provenance_is_valid(
            protected
        )
        is False
    )

    monkeypatch.setattr(
        strategy_proposals,
        "active_proposal_exists",
        lambda *args, **kwargs: False,
    )

    def evidence_must_not_run(*args, **kwargs):
        raise AssertionError(
            "Evidence assessment ran after "
            "provenance validation failed."
        )

    monkeypatch.setattr(
        strategy_proposals,
        "assess_proposal_evidence",
        evidence_must_not_run,
    )

    def save_must_not_run(*args, **kwargs):
        raise AssertionError(
            "Proposal save ran after "
            "provenance validation failed."
        )

    monkeypatch.setattr(
        strategy_proposals,
        "save_proposal",
        save_must_not_run,
    )

    proposal = (
        strategy_proposals.propose_strategy(
            champion_version=(
                CHAMPION_VERSION
            ),
            current_parameters=(
                CURRENT_PARAMETERS
            ),
            paper_summary={},
            selection_dataset=protected,
        )
    )

    assert proposal is None
