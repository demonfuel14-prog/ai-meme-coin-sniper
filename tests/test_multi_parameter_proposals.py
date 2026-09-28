import pytest

from python.strategy_candidate_generator import (
    generate_strategy_candidates,
)
from python.strategy_parameter_registry import (
    StrategyParameterValidationError,
)
from python.strategy_proposals import (
    build_proposal,
)


CURRENT_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


READY_PERFORMANCE = {
    "ready": True,
    "closed_trades": 50,
    "win_rate": 25.0,
    "profit_factor": 0.8,
    "total_pnl": -100.0,
    "average_win": 20.0,
    "average_loss": 10.0,
}


NOT_READY_PERFORMANCE = {
    **READY_PERFORMANCE,
    "ready": False,
    "closed_trades": 10,
}


def _candidate_for(
    parameter_name,
    proposed_value,
):
    candidates = generate_strategy_candidates(
        CURRENT_PARAMETERS
    )

    for candidate in candidates:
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


def test_build_proposal_accepts_score_candidate():
    candidate = _candidate_for(
        "score_threshold",
        70,
    )

    proposal = build_proposal(
        champion_version="strategy_14",
        current_parameters=CURRENT_PARAMETERS,
        performance=READY_PERFORMANCE,
        candidate=candidate,
    )

    assert proposal is not None

    assert (
        proposal["current_parameters"]
        == CURRENT_PARAMETERS
    )

    assert proposal["proposed_parameters"] == {
        "score_threshold": 70,
    }

    assert (
        proposal["automatic_promotion_allowed"]
        is False
    )


def test_build_proposal_accepts_stop_loss_candidate():
    candidate = _candidate_for(
        "stop_loss_pct",
        10.0,
    )

    proposal = build_proposal(
        champion_version="strategy_14",
        current_parameters=CURRENT_PARAMETERS,
        performance=READY_PERFORMANCE,
        candidate=candidate,
    )

    assert proposal is not None

    assert (
        proposal["current_parameters"]
        == CURRENT_PARAMETERS
    )

    assert proposal["proposed_parameters"] == {
        "stop_loss_pct": 10.0,
    }

    assert proposal["evidence"] == READY_PERFORMANCE

    assert (
        proposal["automatic_promotion_allowed"]
        is False
    )


def test_build_proposal_accepts_take_profit_candidate():
    candidate = _candidate_for(
        "take_profit_pct",
        25.0,
    )

    proposal = build_proposal(
        champion_version="strategy_14",
        current_parameters=CURRENT_PARAMETERS,
        performance=READY_PERFORMANCE,
        candidate=candidate,
    )

    assert proposal is not None

    assert (
        proposal["current_parameters"]
        == CURRENT_PARAMETERS
    )

    assert proposal["proposed_parameters"] == {
        "take_profit_pct": 25.0,
    }


def test_build_proposal_requires_ready_performance():
    candidate = _candidate_for(
        "stop_loss_pct",
        10.0,
    )

    proposal = build_proposal(
        champion_version="strategy_14",
        current_parameters=CURRENT_PARAMETERS,
        performance=NOT_READY_PERFORMANCE,
        candidate=candidate,
    )

    assert proposal is None


def test_build_proposal_rejects_multi_parameter_candidate():
    candidate = {
        "candidate_id": "unsafe_multi_change",
        "changed_parameter": "stop_loss_pct",
        "direction": "increase",
        "previous_value": 7.5,
        "proposed_value": 10.0,
        "changes": {
            "stop_loss_pct": 10.0,
            "take_profit_pct": 25.0,
        },
        "parameters": {
            "score_threshold": 65,
            "stop_loss_pct": 10.0,
            "take_profit_pct": 25.0,
        },
    }

    with pytest.raises(
        StrategyParameterValidationError
    ):
        build_proposal(
            champion_version="strategy_14",
            current_parameters=CURRENT_PARAMETERS,
            performance=READY_PERFORMANCE,
            candidate=candidate,
        )


def test_build_proposal_rejects_non_adjacent_change():
    candidate = {
        "candidate_id": "unsafe_stop_loss_jump",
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
        build_proposal(
            champion_version="strategy_14",
            current_parameters=CURRENT_PARAMETERS,
            performance=READY_PERFORMANCE,
            candidate=candidate,
        )


def test_build_proposal_rejects_candidate_for_different_baseline():
    candidate = _candidate_for(
        "stop_loss_pct",
        10.0,
    )

    candidate["previous_value"] = 5.0

    with pytest.raises(
        StrategyParameterValidationError
    ):
        build_proposal(
            champion_version="strategy_14",
            current_parameters=CURRENT_PARAMETERS,
            performance=READY_PERFORMANCE,
            candidate=candidate,
        )


def test_build_proposal_rejects_candidate_parameter_mismatch():
    candidate = _candidate_for(
        "stop_loss_pct",
        10.0,
    )

    candidate["changed_parameter"] = (
        "take_profit_pct"
    )

    with pytest.raises(
        StrategyParameterValidationError
    ):
        build_proposal(
            champion_version="strategy_14",
            current_parameters=CURRENT_PARAMETERS,
            performance=READY_PERFORMANCE,
            candidate=candidate,
        )


def test_build_proposal_does_not_mutate_inputs():
    current = dict(CURRENT_PARAMETERS)

    candidate = _candidate_for(
        "take_profit_pct",
        25.0,
    )

    candidate_before = {
        **candidate,
        "changes": dict(
            candidate["changes"]
        ),
        "parameters": dict(
            candidate["parameters"]
        ),
    }

    performance = dict(
        READY_PERFORMANCE
    )

    build_proposal(
        champion_version="strategy_14",
        current_parameters=current,
        performance=performance,
        candidate=candidate,
    )

    assert current == CURRENT_PARAMETERS
    assert candidate == candidate_before
    assert performance == READY_PERFORMANCE
