from copy import deepcopy
from datetime import datetime, timedelta, timezone
import math

import pytest

from python import strategy_proposals
from python.proposal_evidence import (
    assess_proposal_evidence,
    build_proposal_selection_dataset,
    proposal_selection_provenance_is_valid,
)
from python.strategy_parameter_registry import (
    merge_strategy_parameters,
    validate_strategy_parameters,
)


CHAMPION_VERSION = "strategy_14"

CURRENT_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}

HISTORICAL_DEVELOPMENT_WINS = 15
HISTORICAL_DEVELOPMENT_LOSSES = 50

HISTORICAL_WIN_RATE = 23.076923076923077
HISTORICAL_PROFIT_FACTOR = 0.5753471157355863
HISTORICAL_TOTAL_PNL = -190.8355517725926
HISTORICAL_AVERAGE_WIN = 17.237087569747032
HISTORICAL_AVERAGE_LOSS = 8.987837306375962


def _frozen_historical_selection_dataset():
    """
    Reproduce the protected development sample observed
    during the real Step 17 historical replay.

    The runtime paper-trade JSON is deliberately not read
    here so future trading cannot make this regression test
    change underneath us.
    """

    development_specs = (
        [
            (
                "win",
                HISTORICAL_AVERAGE_WIN,
            )
        ]
        * HISTORICAL_DEVELOPMENT_WINS
        + [
            (
                "loss",
                -HISTORICAL_AVERAGE_LOSS,
            )
        ]
        * HISTORICAL_DEVELOPMENT_LOSSES
    )

    development_count = len(
        development_specs
    )

    total_rows = development_count + 1

    while (
        total_rows
        - math.ceil(total_rows * 0.20)
        != development_count
    ):
        total_rows += 1

    holdout_count = (
        total_rows
        - development_count
    )

    # These later rows exist only to create the chronological
    # holdout. They must not influence candidate selection.
    all_specs = (
        development_specs
        + [
            (
                "win",
                1.0,
            )
        ]
        * holdout_count
    )

    start = datetime(
        2026,
        1,
        1,
        tzinfo=timezone.utc,
    )

    closed_trades = []

    for index, (
        outcome,
        pnl,
    ) in enumerate(all_specs):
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

        closed_trades.append(
            {
                "status": "closed",
                "entry_execution_id": (
                    f"historical-{index:03d}"
                ),
                "strategy_version": (
                    CHAMPION_VERSION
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
                "exit_reason": (
                    "take_profit"
                    if outcome == "win"
                    else "stop_loss"
                ),
            }
        )

    dataset = (
        build_proposal_selection_dataset(
            closed_trades
        )
    )

    assert len(
        dataset["rows"]
    ) == development_count

    return dataset


def _isolate_proposal_persistence(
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


def _historical_proposal(
    monkeypatch,
):
    dataset = (
        _frozen_historical_selection_dataset()
    )

    saved = (
        _isolate_proposal_persistence(
            monkeypatch
        )
    )

    proposal = (
        strategy_proposals.propose_strategy(
            champion_version=(
                CHAMPION_VERSION
            ),
            current_parameters=(
                CURRENT_PARAMETERS
            ),
            paper_summary={
                "closed_trades": 89,
                "win_rate": 17.977528089888,
                "profit_factor": 0.408580769540,
                "total_pnl": -385.044445065644,
            },
            selection_dataset=dataset,
        )
    )

    return proposal, saved


def test_frozen_historical_development_matches_observed_evidence():
    dataset = (
        _frozen_historical_selection_dataset()
    )

    assert (
        proposal_selection_provenance_is_valid(
            dataset
        )
        is True
    )

    evidence = (
        assess_proposal_evidence(
            dataset,
            champion_version=(
                CHAMPION_VERSION
            ),
        )
    )

    assert evidence["ready"] is True
    assert evidence["development_rows"] == 65
    assert evidence["champion_rows"] == 65
    assert evidence["usable_outcome_rows"] == 65
    assert evidence["wins"] == 15
    assert evidence["losses"] == 50
    assert evidence["breakevens"] == 0
    assert evidence["invalid_outcome_rows"] == 0
    assert evidence["blocking_reasons"] == []


def test_frozen_historical_development_matches_observed_performance():
    dataset = (
        _frozen_historical_selection_dataset()
    )

    performance = (
        strategy_proposals
        ._analyze_selection_performance(
            dataset,
            CHAMPION_VERSION,
        )
    )

    assert performance["ready"] is True
    assert performance["closed_trades"] == 65

    assert performance["win_rate"] == pytest.approx(
        HISTORICAL_WIN_RATE
    )

    assert performance["profit_factor"] == pytest.approx(
        HISTORICAL_PROFIT_FACTOR
    )

    assert performance["total_pnl"] == pytest.approx(
        HISTORICAL_TOTAL_PNL
    )

    assert performance["average_win"] == pytest.approx(
        HISTORICAL_AVERAGE_WIN
    )

    assert performance["average_loss"] == pytest.approx(
        HISTORICAL_AVERAGE_LOSS
    )

    assert (
        performance["source"]
        == "verified_champion_development"
    )


def test_frozen_historical_development_selects_score_threshold_70(
    monkeypatch,
):
    proposal, saved = (
        _historical_proposal(
            monkeypatch
        )
    )

    assert proposal is not None

    assert len(saved) == 1
    assert saved[0] == proposal

    assert (
        proposal["candidate_id"]
        == "score_threshold_70"
    )

    assert (
        proposal["proposed_parameters"]
        == {
            "score_threshold": 70,
        }
    )

    assert (
        proposal["current_parameters"]
        == CURRENT_PARAMETERS
    )

    assert (
        proposal[
            "automatic_promotion_allowed"
        ]
        is False
    )

    evidence = (
        proposal[
            "proposal_evidence"
        ]
    )

    assert evidence["ready"] is True
    assert evidence["wins"] == 15
    assert evidence["losses"] == 50


def test_historical_candidate_is_registry_valid_single_parameter_change(
    monkeypatch,
):
    proposal, _ = (
        _historical_proposal(
            monkeypatch
        )
    )

    assert proposal is not None

    validated_current = (
        validate_strategy_parameters(
            proposal[
                "current_parameters"
            ],
            require_all=True,
        )
    )

    merged = (
        merge_strategy_parameters(
            validated_current,
            proposal[
                "proposed_parameters"
            ],
        )
    )

    assert merged == {
        "score_threshold": 70,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }

    changed = {
        name
        for name, value
        in merged.items()
        if (
            value
            != validated_current[
                name
            ]
        )
    }

    assert changed == {
        "score_threshold",
    }
