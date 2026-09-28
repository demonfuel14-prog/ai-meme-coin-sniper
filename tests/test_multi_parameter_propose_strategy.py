import json

import pytest

from python import strategy_proposals
from python.strategy_candidate_generator import (
    generate_strategy_candidates,
)
from python.strategy_parameter_registry import (
    StrategyParameterValidationError,
)


CURRENT_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


WEAK_SUMMARY = {
    "closed_trades": 50,
    "win_rate": 25.0,
    "profit_factor": 0.8,
    "total_pnl": -100.0,
    "average_win": 20.0,
    "average_loss": -10.0,
}


HEALTHY_SUMMARY = {
    "closed_trades": 50,
    "win_rate": 50.0,
    "profit_factor": 1.5,
    "total_pnl": 100.0,
    "average_win": 20.0,
    "average_loss": -10.0,
}


NOT_READY_SUMMARY = {
    **WEAK_SUMMARY,
    "closed_trades": 10,
}


def _candidate_for(
    parameter_name,
    proposed_value,
):
    for candidate in generate_strategy_candidates(
        CURRENT_PARAMETERS
    ):
        if (
            candidate["changed_parameter"]
            == parameter_name
            and candidate["proposed_value"]
            == proposed_value
        ):
            return candidate

    raise AssertionError(
        "Expected candidate was not generated: "
        f"{parameter_name}={proposed_value}"
    )


def _set_history_path(
    tmp_path,
    monkeypatch,
):
    history_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    monkeypatch.setattr(
        strategy_proposals,
        "PROPOSAL_HISTORY_PATH",
        history_path,
    )

    return history_path


def test_explicit_stop_loss_candidate_can_be_proposed(
    tmp_path,
    monkeypatch,
):
    history_path = _set_history_path(
        tmp_path,
        monkeypatch,
    )

    candidate = _candidate_for(
        "stop_loss_pct",
        10.0,
    )

    proposal = strategy_proposals.propose_strategy(
        champion_version="strategy_14",
        current_parameters=CURRENT_PARAMETERS,
        paper_summary=WEAK_SUMMARY,
        candidate=candidate,
    )

    assert proposal is not None

    assert proposal["current_parameters"] == (
        CURRENT_PARAMETERS
    )

    assert proposal["proposed_parameters"] == {
        "stop_loss_pct": 10.0,
    }

    assert (
        proposal["automatic_promotion_allowed"]
        is False
    )

    history = json.loads(
        history_path.read_text(
            encoding="utf-8"
        )
    )

    assert len(history) == 1
    assert history[0] == proposal


def test_explicit_take_profit_candidate_can_be_proposed(
    tmp_path,
    monkeypatch,
):
    _set_history_path(
        tmp_path,
        monkeypatch,
    )

    candidate = _candidate_for(
        "take_profit_pct",
        25.0,
    )

    proposal = strategy_proposals.propose_strategy(
        champion_version="strategy_14",
        current_parameters=CURRENT_PARAMETERS,
        paper_summary=WEAK_SUMMARY,
        candidate=candidate,
    )

    assert proposal is not None

    assert proposal["proposed_parameters"] == {
        "take_profit_pct": 25.0,
    }


def test_automatic_weak_performance_uses_one_stricter_score_step(
    tmp_path,
    monkeypatch,
):
    _set_history_path(
        tmp_path,
        monkeypatch,
    )

    proposal = strategy_proposals.propose_strategy(
        champion_version="strategy_14",
        current_parameters=CURRENT_PARAMETERS,
        paper_summary=WEAK_SUMMARY,
    )

    assert proposal is not None

    assert proposal["proposed_parameters"] == {
        "score_threshold": 70,
    }

    assert proposal["current_parameters"] == (
        CURRENT_PARAMETERS
    )


def test_automatic_path_does_not_guess_exit_change(
    tmp_path,
    monkeypatch,
):
    _set_history_path(
        tmp_path,
        monkeypatch,
    )

    proposal = strategy_proposals.propose_strategy(
        champion_version="strategy_14",
        current_parameters=CURRENT_PARAMETERS,
        paper_summary=WEAK_SUMMARY,
    )

    assert proposal is not None

    assert set(
        proposal["proposed_parameters"]
    ) == {
        "score_threshold",
    }


def test_healthy_performance_creates_no_automatic_proposal(
    tmp_path,
    monkeypatch,
):
    history_path = _set_history_path(
        tmp_path,
        monkeypatch,
    )

    proposal = strategy_proposals.propose_strategy(
        champion_version="strategy_14",
        current_parameters=CURRENT_PARAMETERS,
        paper_summary=HEALTHY_SUMMARY,
    )

    assert proposal is None
    assert not history_path.exists()


def test_not_ready_creates_no_proposal(
    tmp_path,
    monkeypatch,
):
    history_path = _set_history_path(
        tmp_path,
        monkeypatch,
    )

    candidate = _candidate_for(
        "stop_loss_pct",
        10.0,
    )

    proposal = strategy_proposals.propose_strategy(
        champion_version="strategy_14",
        current_parameters=CURRENT_PARAMETERS,
        paper_summary=NOT_READY_SUMMARY,
        candidate=candidate,
    )

    assert proposal is None
    assert not history_path.exists()


def test_invalid_explicit_candidate_is_rejected_before_write(
    tmp_path,
    monkeypatch,
):
    history_path = _set_history_path(
        tmp_path,
        monkeypatch,
    )

    candidate = {
        "candidate_id": "unsafe_jump",
        "changed_parameter": "stop_loss_pct",
        "direction": "increase",
        "previous_value": 7.5,
        "proposed_value": 12.5,
        "changes": {
            "stop_loss_pct": 12.5,
        },
        "parameters": {
            "score_threshold": 65,
            "stop_loss_pct": 12.5,
            "take_profit_pct": 20.0,
        },
    }

    with pytest.raises(
        StrategyParameterValidationError
    ):
        strategy_proposals.propose_strategy(
            champion_version="strategy_14",
            current_parameters=CURRENT_PARAMETERS,
            paper_summary=WEAK_SUMMARY,
            candidate=candidate,
        )

    assert not history_path.exists()


def test_existing_active_proposal_blocks_another(
    tmp_path,
    monkeypatch,
):
    _set_history_path(
        tmp_path,
        monkeypatch,
    )

    first = strategy_proposals.propose_strategy(
        champion_version="strategy_14",
        current_parameters=CURRENT_PARAMETERS,
        paper_summary=WEAK_SUMMARY,
    )

    assert first is not None

    candidate = _candidate_for(
        "take_profit_pct",
        25.0,
    )

    second = strategy_proposals.propose_strategy(
        champion_version="strategy_14",
        current_parameters=CURRENT_PARAMETERS,
        paper_summary=WEAK_SUMMARY,
        candidate=candidate,
    )

    assert second is None


def test_upper_score_boundary_creates_no_automatic_proposal(
    tmp_path,
    monkeypatch,
):
    history_path = _set_history_path(
        tmp_path,
        monkeypatch,
    )

    current = {
        **CURRENT_PARAMETERS,
        "score_threshold": 80,
    }

    proposal = strategy_proposals.propose_strategy(
        champion_version="strategy_14",
        current_parameters=current,
        paper_summary=WEAK_SUMMARY,
    )

    assert proposal is None
    assert not history_path.exists()
