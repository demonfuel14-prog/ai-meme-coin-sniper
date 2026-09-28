from copy import deepcopy
from datetime import (
    datetime,
    timedelta,
    timezone,
)
import math

import pytest

from python import strategy_proposals
from python.learning_safeguards import (
    fingerprint_learning_dataset,
)
from python.proposal_evidence import (
    build_proposal_selection_dataset,
)
from python.strategy_candidate_generator import (
    generate_strategy_candidates,
)


CHAMPION_VERSION = "strategy_14"

CURRENT_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}

WEAK_SUMMARY = {
    "closed_trades": 1000,
    "win_rate": 20.0,
    "profit_factor": 0.7,
    "total_pnl": -100.0,
    "average_win": 10.0,
    "average_loss": -8.0,
}


def _row(
    index,
    outcome,
    strategy_version=CHAMPION_VERSION,
):
    if outcome == "win":
        pnl = 10.0
    elif outcome == "loss":
        pnl = -8.0
    else:
        pnl = 0.0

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
            "realized_pnl_usd": pnl,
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
    """Build evidence through the real protected pipeline.

    The requested outcome counts describe the development
    sample. Later rows are added only to supply the protected
    chronological holdout.
    """

    development_specs = []

    for outcome, count in (
        ("win", wins),
        ("loss", losses),
        ("breakeven", breakevens),
    ):
        development_specs.extend(
            [outcome] * count
        )

    development_count = len(
        development_specs
    )

    if development_count < 1:
        raise ValueError(
            "Integration fixture requires at "
            "least one development row."
        )

    # Find the smallest raw dataset whose default
    # 20% chronological holdout leaves exactly the
    # requested number of development rows.
    total_rows = (
        development_count + 1
    )

    while (
        total_rows
        - math.ceil(
            total_rows * 0.20
        )
        != development_count
    ):
        total_rows += 1

    holdout_count = (
        total_rows
        - development_count
    )

    outcomes = (
        development_specs
        + ["win"] * holdout_count
    )

    start = datetime(
        2026,
        1,
        1,
        tzinfo=timezone.utc,
    )

    closed_trades = []

    for index, outcome in enumerate(
        outcomes
    ):
        opened_at = (
            start
            + timedelta(
                hours=index * 2
            )
        )

        closed_at = (
            opened_at
            + timedelta(
                minutes=30
            )
        )

        if outcome == "win":
            pnl = 10.0
            exit_reason = "take_profit"
        elif outcome == "loss":
            pnl = -8.0
            exit_reason = "stop_loss"
        else:
            pnl = 0.0
            exit_reason = "manual"

        closed_trades.append(
            {
                "status": "closed",
                "entry_execution_id": (
                    f"trade-{index:03d}"
                ),
                "strategy_version": (
                    strategy_version
                ),
                "opened_at": (
                    opened_at.isoformat()
                ),
                "closed_at": (
                    closed_at.isoformat()
                ),
                "score": 70,
                "liquidity_at_entry": 10000.0,
                "market_price_at_signal": 0.001,
                "volume_at_entry": 5000.0,
                "realized_pnl_usd": pnl,
                "realized_pnl_pct": pnl,
                "exit_reason": exit_reason,
            }
        )

    dataset = (
        build_proposal_selection_dataset(
            closed_trades
        )
    )

    # Verify the fixture itself produced exactly the
    # development sample requested by the test.
    assert len(
        dataset["rows"]
    ) == development_count

    return dataset


def _score_candidate():
    candidates = generate_strategy_candidates(
        CURRENT_PARAMETERS
    )

    return next(
        candidate
        for candidate in candidates
        if (
            candidate["changed_parameter"]
            == "score_threshold"
            and candidate["proposed_value"]
            == 70
        )
    )


def _isolate_persistence(
    monkeypatch,
):
    saved = []

    monkeypatch.setattr(
        strategy_proposals,
        "active_proposal_exists",
        lambda champion_version: False,
    )

    def fake_save(proposal):
        saved.append(
            deepcopy(proposal)
        )
        return True

    monkeypatch.setattr(
        strategy_proposals,
        "save_proposal",
        fake_save,
    )

    return saved


def test_missing_learning_evidence_blocks_proposal(
    monkeypatch,
):
    saved = _isolate_persistence(
        monkeypatch
    )

    proposal = (
        strategy_proposals.propose_strategy(
            champion_version=CHAMPION_VERSION,
            current_parameters=CURRENT_PARAMETERS,
            paper_summary=WEAK_SUMMARY,
            candidate=_score_candidate(),
        )
    )

    assert proposal is None
    assert saved == []


def test_large_aggregate_summary_cannot_bypass_small_development_set(
    monkeypatch,
):
    saved = _isolate_persistence(
        monkeypatch
    )

    dataset = _selection_dataset(
        wins=4,
        losses=15,
        breakevens=5,
    )

    proposal = (
        strategy_proposals.propose_strategy(
            champion_version=CHAMPION_VERSION,
            current_parameters=CURRENT_PARAMETERS,
            paper_summary=WEAK_SUMMARY,
            candidate=_score_candidate(),
            selection_dataset=dataset,
        )
    )

    assert proposal is None
    assert saved == []


def test_other_strategy_evidence_cannot_authorize_champion_proposal(
    monkeypatch,
):
    saved = _isolate_persistence(
        monkeypatch
    )

    dataset = _selection_dataset(
        strategy_version="strategy_13",
    )

    proposal = (
        strategy_proposals.propose_strategy(
            champion_version=CHAMPION_VERSION,
            current_parameters=CURRENT_PARAMETERS,
            paper_summary=WEAK_SUMMARY,
            candidate=_score_candidate(),
            selection_dataset=dataset,
        )
    )

    assert proposal is None
    assert saved == []


def test_ready_learning_evidence_allows_proposal(
    monkeypatch,
):
    saved = _isolate_persistence(
        monkeypatch
    )

    dataset = _selection_dataset()

    proposal = (
        strategy_proposals.propose_strategy(
            champion_version=CHAMPION_VERSION,
            current_parameters=CURRENT_PARAMETERS,
            paper_summary=WEAK_SUMMARY,
            candidate=_score_candidate(),
            selection_dataset=dataset,
        )
    )

    assert proposal is not None
    assert len(saved) == 1
    assert saved[0] == proposal


def test_proposal_records_learning_evidence(
    monkeypatch,
):
    saved = _isolate_persistence(
        monkeypatch
    )

    dataset = _selection_dataset()

    proposal = (
        strategy_proposals.propose_strategy(
            champion_version=CHAMPION_VERSION,
            current_parameters=CURRENT_PARAMETERS,
            paper_summary=WEAK_SUMMARY,
            candidate=_score_candidate(),
            selection_dataset=dataset,
        )
    )

    evidence = proposal[
        "proposal_evidence"
    ]

    assert evidence["ready"] is True
    assert evidence[
        "champion_version"
    ] == CHAMPION_VERSION

    assert evidence[
        "champion_rows"
    ] == 25

    assert evidence[
        "usable_outcome_rows"
    ] == 25

    assert evidence[
        "selection_dataset_fingerprint"
    ] == fingerprint_learning_dataset(
        dataset
    )

    assert saved[0][
        "proposal_evidence"
    ] == evidence


def test_proposal_evidence_does_not_mutate_dataset(
    monkeypatch,
):
    _isolate_persistence(
        monkeypatch
    )

    dataset = _selection_dataset()
    before = deepcopy(dataset)

    strategy_proposals.propose_strategy(
        champion_version=CHAMPION_VERSION,
        current_parameters=CURRENT_PARAMETERS,
        paper_summary=WEAK_SUMMARY,
        candidate=_score_candidate(),
        selection_dataset=dataset,
    )

    assert dataset == before


HEALTHY_AGGREGATE_SUMMARY = {
    "closed_trades": 1000,
    "win_rate": 80.0,
    "profit_factor": 3.0,
    "total_pnl": 1000.0,
    "average_win": 10.0,
    "average_loss": -5.0,
}


def test_automatic_selection_ignores_weak_aggregate_when_development_is_healthy(
    monkeypatch,
):
    """Holdout/full-history weakness must not trigger selection."""

    saved = _isolate_persistence(
        monkeypatch
    )

    # 25 usable current-Champion development rows:
    # 20 wins, 5 losses.
    #
    # With the fixture PnLs this development sample is
    # strongly positive and should NOT trigger the
    # automatic stricter-score proposal.
    dataset = _selection_dataset(
        wins=20,
        losses=5,
        breakevens=0,
    )

    proposal = (
        strategy_proposals.propose_strategy(
            champion_version=CHAMPION_VERSION,
            current_parameters=CURRENT_PARAMETERS,
            paper_summary=WEAK_SUMMARY,
            selection_dataset=dataset,
        )
    )

    assert proposal is None
    assert saved == []


def test_automatic_selection_uses_development_performance_when_aggregate_is_healthy(
    monkeypatch,
):
    """Development weakness must drive automatic selection."""

    saved = _isolate_persistence(
        monkeypatch
    )

    # 25 usable current-Champion development rows:
    # 5 wins, 20 losses.
    #
    # This satisfies the evidence minimums but is weak
    # enough to trigger the conservative automatic
    # score-threshold experiment.
    dataset = _selection_dataset(
        wins=5,
        losses=20,
        breakevens=0,
    )

    proposal = (
        strategy_proposals.propose_strategy(
            champion_version=CHAMPION_VERSION,
            current_parameters=CURRENT_PARAMETERS,
            paper_summary=(
                HEALTHY_AGGREGATE_SUMMARY
            ),
            selection_dataset=dataset,
        )
    )

    assert proposal is not None
    assert len(saved) == 1
    assert saved[0] == proposal
