import json
import math
from copy import deepcopy
from datetime import datetime, timedelta, timezone

from python import strategy_proposals
from python.learning_history import (
    evaluate_and_record_learning,
    load_learning_history,
)
from python.proposal_evidence import (
    assess_proposal_evidence,
    build_proposal_selection_dataset,
    proposal_selection_provenance_is_valid,
)


CHAMPION_VERSION = "strategy_14"

CURRENT_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def _closed_trades_for_development(
    development_outcomes,
):
    development_count = len(
        development_outcomes
    )

    if development_count < 1:
        raise ValueError(
            "At least one development outcome is required."
        )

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
        list(
            development_outcomes
        )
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

        elif outcome == "breakeven":
            pnl = 0.0
            exit_reason = "manual"

        else:
            raise ValueError(
                f"Unsupported outcome: {outcome}"
            )

        closed_trades.append(
            {
                "status": "closed",
                "entry_execution_id": (
                    f"real-pipeline-{index:03d}"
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
                "exit_reason": exit_reason,
            }
        )

    return closed_trades


def _isolated_paths(
    tmp_path,
    monkeypatch,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    learning_path = (
        tmp_path
        / "learning_history.json"
    )

    monkeypatch.setattr(
        strategy_proposals,
        "PROPOSAL_HISTORY_PATH",
        proposal_path,
    )

    return (
        proposal_path,
        learning_path,
    )


def test_real_protected_pipeline_creates_and_persists_proposal(
    tmp_path,
    monkeypatch,
):
    proposal_path, learning_path = (
        _isolated_paths(
            tmp_path,
            monkeypatch,
        )
    )

    closed_trades = (
        _closed_trades_for_development(
            (
                ["win"] * 15
                + ["loss"] * 50
            )
        )
    )

    selection_dataset = (
        build_proposal_selection_dataset(
            closed_trades
        )
    )

    assert (
        proposal_selection_provenance_is_valid(
            selection_dataset
        )
        is True
    )

    assert len(
        selection_dataset["rows"]
    ) == 65

    evidence = assess_proposal_evidence(
        selection_dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert evidence["ready"] is True
    assert evidence["champion_rows"] == 65
    assert evidence["usable_outcome_rows"] == 65
    assert evidence["wins"] == 15
    assert evidence["losses"] == 50

    result = evaluate_and_record_learning(
        champion_version=CHAMPION_VERSION,
        current_parameters=deepcopy(
            CURRENT_PARAMETERS
        ),
        paper_summary={
            "closed_trades": deepcopy(
                closed_trades
            ),
        },
        selection_dataset=selection_dataset,
        learning_history_path=learning_path,
    )

    assert (
        result["status"]
        == "PROPOSAL_CREATED"
    )

    assert result["history_recorded"] is True
    assert result["proposal"] is not None

    proposal = result["proposal"]

    assert (
        proposal["champion_version"]
        == CHAMPION_VERSION
    )

    assert (
        proposal["current_parameters"]
        == CURRENT_PARAMETERS
    )

    assert (
        proposal["proposal_evidence"]
        == evidence
    )

    assert proposal_path.exists()
    assert learning_path.exists()

    persisted_proposals = json.loads(
        proposal_path.read_text(
            encoding="utf-8"
        )
    )

    assert len(
        persisted_proposals
    ) == 1

    assert (
        persisted_proposals[0][
            "proposal_id"
        ]
        == proposal[
            "proposal_id"
        ]
    )

    history = load_learning_history(
        learning_path
    )

    assert len(history) == 1

    assert (
        history[0]["result"]
        == "PROPOSAL_CREATED"
    )

    assert (
        history[0]["proposal_id"]
        == proposal[
            "proposal_id"
        ]
    )

    assert (
        history[0][
            "selection_dataset_fingerprint"
        ]
        == evidence[
            "selection_dataset_fingerprint"
        ]
    )

    second = evaluate_and_record_learning(
        champion_version=CHAMPION_VERSION,
        current_parameters=deepcopy(
            CURRENT_PARAMETERS
        ),
        paper_summary={
            "closed_trades": deepcopy(
                closed_trades
            ),
        },
        selection_dataset=selection_dataset,
        learning_history_path=learning_path,
    )

    assert (
        second["status"]
        == "SKIPPED_ACTIVE_PROPOSAL"
    )

    assert (
        second["recovery"][
            "already_present"
        ]
        == 1
    )

    assert len(
        json.loads(
            proposal_path.read_text(
                encoding="utf-8"
            )
        )
    ) == 1

    assert len(
        load_learning_history(
            learning_path
        )
    ) == 1


def test_real_protected_pipeline_persists_insufficient_evidence(
    tmp_path,
    monkeypatch,
):
    proposal_path, learning_path = (
        _isolated_paths(
            tmp_path,
            monkeypatch,
        )
    )

    closed_trades = (
        _closed_trades_for_development(
            (
                ["win"] * 2
                + ["loss"] * 8
            )
        )
    )

    selection_dataset = (
        build_proposal_selection_dataset(
            closed_trades
        )
    )

    assert (
        proposal_selection_provenance_is_valid(
            selection_dataset
        )
        is True
    )

    assert len(
        selection_dataset["rows"]
    ) == 10

    evidence = assess_proposal_evidence(
        selection_dataset,
        champion_version=CHAMPION_VERSION,
    )

    assert evidence["ready"] is False
    assert evidence["champion_rows"] == 10
    assert evidence["wins"] == 2
    assert evidence["losses"] == 8
    assert evidence["blocking_reasons"]

    result = evaluate_and_record_learning(
        champion_version=CHAMPION_VERSION,
        current_parameters=deepcopy(
            CURRENT_PARAMETERS
        ),
        paper_summary={
            "closed_trades": deepcopy(
                closed_trades
            ),
        },
        selection_dataset=selection_dataset,
        learning_history_path=learning_path,
    )

    assert result["status"] == "NO_PROPOSAL"
    assert result["history_recorded"] is True
    assert result["proposal"] is None

    assert not proposal_path.exists()
    assert learning_path.exists()

    history = load_learning_history(
        learning_path
    )

    assert len(history) == 1
    assert history[0]["result"] == "NO_PROPOSAL"
    assert history[0]["proposal_id"] is None

    assert (
        history[0]["proposal_evidence"]
        == evidence
    )

    second = evaluate_and_record_learning(
        champion_version=CHAMPION_VERSION,
        current_parameters=deepcopy(
            CURRENT_PARAMETERS
        ),
        paper_summary={
            "closed_trades": deepcopy(
                closed_trades
            ),
        },
        selection_dataset=selection_dataset,
        learning_history_path=learning_path,
    )

    assert (
        second["status"]
        == "ALREADY_RECORDED"
    )

    assert second["history_recorded"] is False

    assert len(
        load_learning_history(
            learning_path
        )
    ) == 1

    assert not proposal_path.exists()
