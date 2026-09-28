import json

import pytest

from python import challenger_testing
from python.strategy_parameter_registry import (
    StrategyParameterValidationError,
)


CURRENT_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def _proposal(
    proposed_parameters,
    current_parameters=None,
):
    if current_parameters is None:
        current_parameters = dict(
            CURRENT_PARAMETERS
        )

    return {
        "proposal_id": "proposal_step11g",
        "created_at": (
            "2026-09-28T00:00:00+00:00"
        ),
        "status": "PROPOSED",
        "champion_version": "strategy_14",
        "proposed_challenger_version": (
            "strategy_14_candidate"
        ),
        "current_parameters": (
            current_parameters
        ),
        "proposed_parameters": (
            proposed_parameters
        ),
        "reasons": [
            "Step 11G contract test."
        ],
        "evidence": {
            "ready": True,
        },
        "automatic_promotion_allowed": False,
    }


def _prepare(
    tmp_path,
    monkeypatch,
    proposal,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    state_path = (
        tmp_path
        / "challenger_test_state.json"
    )

    proposal_path.write_text(
        json.dumps(
            [proposal],
            indent=2,
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        challenger_testing,
        "PROPOSAL_HISTORY_PATH",
        proposal_path,
    )

    monkeypatch.setattr(
        challenger_testing,
        "CHALLENGER_TEST_STATE_PATH",
        state_path,
    )

    return (
        proposal_path,
        state_path,
    )


def test_stop_loss_proposal_creates_complete_test_parameters(
    tmp_path,
    monkeypatch,
):
    proposal_path, state_path = _prepare(
        tmp_path,
        monkeypatch,
        _proposal(
            {
                "stop_loss_pct": 10.0,
            }
        ),
    )

    state = (
        challenger_testing.start_challenger_test(
            "strategy_14"
        )
    )

    assert state is not None

    assert state["champion_parameters"] == {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }

    assert state["challenger_parameters"] == {
        "score_threshold": 65,
        "stop_loss_pct": 10.0,
        "take_profit_pct": 20.0,
    }

    assert (
        state["automatic_promotion_allowed"]
        is False
    )

    assert state_path.exists()

    persisted_state = json.loads(
        state_path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        persisted_state["challenger_parameters"]
        == state["challenger_parameters"]
    )

    history = json.loads(
        proposal_path.read_text(
            encoding="utf-8"
        )
    )

    assert history[0]["status"] == "TESTING"

    # Starting a test must not rewrite the proposal's
    # partial parameter change into a full configuration.
    assert history[0]["proposed_parameters"] == {
        "stop_loss_pct": 10.0,
    }


def test_take_profit_proposal_creates_complete_test_parameters(
    tmp_path,
    monkeypatch,
):
    _prepare(
        tmp_path,
        monkeypatch,
        _proposal(
            {
                "take_profit_pct": 25.0,
            }
        ),
    )

    state = (
        challenger_testing.start_challenger_test(
            "strategy_14"
        )
    )

    assert state["champion_parameters"] == (
        CURRENT_PARAMETERS
    )

    assert state["challenger_parameters"] == {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 25.0,
    }


def test_score_threshold_proposal_keeps_exit_parameters(
    tmp_path,
    monkeypatch,
):
    _prepare(
        tmp_path,
        monkeypatch,
        _proposal(
            {
                "score_threshold": 70,
            }
        ),
    )

    state = (
        challenger_testing.start_challenger_test(
            "strategy_14"
        )
    )

    assert state["champion_parameters"] == (
        CURRENT_PARAMETERS
    )

    assert state["challenger_parameters"] == {
        "score_threshold": 70,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }


def test_legacy_threshold_only_proposal_is_hydrated(
    tmp_path,
    monkeypatch,
):
    proposal_path, _ = _prepare(
        tmp_path,
        monkeypatch,
        _proposal(
            {
                "score_threshold": 75,
            },
            current_parameters={
                "score_threshold": 65,
            },
        ),
    )

    state = (
        challenger_testing.start_challenger_test(
            "strategy_14"
        )
    )

    assert state["champion_parameters"] == {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }

    assert state["challenger_parameters"] == {
        "score_threshold": 75,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }

    # Compatibility hydration is in-memory/state only.
    # Do not rewrite historical proposal parameters.
    history = json.loads(
        proposal_path.read_text(
            encoding="utf-8"
        )
    )

    assert history[0]["current_parameters"] == {
        "score_threshold": 65,
    }

    assert history[0]["proposed_parameters"] == {
        "score_threshold": 75,
    }


def test_unsafe_exit_parameter_is_rejected_before_state_write(
    tmp_path,
    monkeypatch,
):
    _, state_path = _prepare(
        tmp_path,
        monkeypatch,
        _proposal(
            {
                "stop_loss_pct": 30.0,
            }
        ),
    )

    with pytest.raises(
        StrategyParameterValidationError
    ):
        challenger_testing.start_challenger_test(
            "strategy_14"
        )

    assert not state_path.exists()


def test_unknown_parameter_is_rejected_before_state_write(
    tmp_path,
    monkeypatch,
):
    _, state_path = _prepare(
        tmp_path,
        monkeypatch,
        _proposal(
            {
                "not_a_real_parameter": 10,
            }
        ),
    )

    with pytest.raises(
        StrategyParameterValidationError
    ):
        challenger_testing.start_challenger_test(
            "strategy_14"
        )

    assert not state_path.exists()


def test_experiment_parameter_snapshots_are_isolated():
    current_parameters = {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }

    proposed_parameters = {
        "stop_loss_pct": 10.0,
    }

    (
        champion_parameters,
        challenger_parameters,
    ) = (
        challenger_testing
        .build_experiment_parameter_snapshots(
            current_parameters,
            proposed_parameters,
        )
    )

    assert champion_parameters == {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }

    assert challenger_parameters == {
        "score_threshold": 65,
        "stop_loss_pct": 10.0,
        "take_profit_pct": 20.0,
    }

    assert (
        champion_parameters
        is not challenger_parameters
    )

    challenger_parameters[
        "take_profit_pct"
    ] = 25.0

    assert (
        champion_parameters["take_profit_pct"]
        == 20.0
    )


def test_experiment_snapshots_do_not_alias_source_parameters():
    current_parameters = {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }

    proposed_parameters = {
        "score_threshold": 70,
    }

    (
        champion_parameters,
        challenger_parameters,
    ) = (
        challenger_testing
        .build_experiment_parameter_snapshots(
            current_parameters,
            proposed_parameters,
        )
    )

    current_parameters["stop_loss_pct"] = 25.0
    proposed_parameters["score_threshold"] = 80

    assert champion_parameters == {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }

    assert challenger_parameters == {
        "score_threshold": 70,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }


def test_challenger_test_freezes_execution_model(
    tmp_path,
    monkeypatch,
):
    _, state_path = _prepare(
        tmp_path,
        monkeypatch,
        _proposal(
            {
                "score_threshold": 70,
            }
        ),
    )

    expected_model = (
        challenger_testing
        .get_execution_model_config()
    )

    state = (
        challenger_testing
        .start_challenger_test(
            "strategy_14"
        )
    )

    assert state is not None
    assert state["execution_model"] == (
        expected_model
    )

    persisted_state = json.loads(
        state_path.read_text(
            encoding="utf-8"
        )
    )

    assert persisted_state[
        "execution_model"
    ] == expected_model


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        (
            "default_network_fee_usd",
            0.02,
        ),
        (
            "default_slippage_pct",
            0.01,
        ),
        (
            "default_trading_fee_pct",
            0.01,
        ),
    ],
)
def test_active_challenger_rejects_execution_model_change(
    monkeypatch,
    field,
    replacement,
):
    frozen_model = (
        challenger_testing
        .get_execution_model_config()
    )

    state = {
        "status": "TESTING",
        "execution_model": dict(
            frozen_model
        ),
    }

    changed_model = dict(
        frozen_model
    )

    changed_model[field] = replacement

    monkeypatch.setattr(
        challenger_testing,
        "get_execution_model_config",
        lambda: dict(changed_model),
    )

    with pytest.raises(
        RuntimeError,
        match="Execution model changed",
    ):
        challenger_testing.validate_execution_model_snapshot(
            state
        )


def test_active_challenger_requires_execution_model():
    state = {
        "status": "TESTING",
    }

    with pytest.raises(
        RuntimeError,
        match="missing its frozen execution model",
    ):
        challenger_testing.validate_execution_model_snapshot(
            state
        )
