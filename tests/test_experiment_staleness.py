import inspect
import json

import pytest

from python.champion_config_store import (
    build_champion_config,
)
from python.experiment_contract import (
    TEST_STATUS_DECIDED,
    TEST_STATUS_DRAINING,
    TEST_STATUS_EVALUATION_READY,
    TEST_STATUS_STALE_CHAMPION,
    TEST_STATUS_TESTING,
)
from python.experiment_staleness import (
    EXPERIMENT_STALENESS_VERSION,
    ExperimentStalenessError,
    reconcile_stale_active_experiment_after_promotion,
)
from python.proposal_staleness import (
    PROPOSAL_STATUS_STALE_CHAMPION,
)


OLD_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}

NEW_PARAMETERS = {
    "score_threshold": 70,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def _champion(
    version="strategy_15",
):
    return build_champion_config(
        version,
        NEW_PARAMETERS,
    )


def _state(
    status=TEST_STATUS_TESTING,
    *,
    proposal_id="proposal_active",
    test_id="test_active",
    champion_version="strategy_14",
):
    return {
        "test_id": test_id,
        "proposal_id": proposal_id,
        "status": status,
        "champion_version": (
            champion_version
        ),
        "champion_parameters": dict(
            OLD_PARAMETERS
        ),
        "challenger_version": (
            "strategy_14_candidate"
        ),
        "challenger_parameters": dict(
            NEW_PARAMETERS
        ),
        "automatic_promotion_allowed": False,
    }


def _proposal(
    *,
    status="TESTING",
    proposal_id="proposal_active",
    test_id="test_active",
    champion_version="strategy_14",
):
    return {
        "proposal_id": proposal_id,
        "test_id": test_id,
        "status": status,
        "champion_version": (
            champion_version
        ),
        "proposed_challenger_version": (
            "strategy_14_candidate"
        ),
        "current_parameters": dict(
            OLD_PARAMETERS
        ),
        "proposed_parameters": {
            "score_threshold": 70,
        },
        "automatic_promotion_allowed": False,
    }


def _write(
    path,
    value,
):
    path.write_text(
        json.dumps(
            value,
            indent=2,
        ),
        encoding="utf-8",
    )


def _read(path):
    return json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )


def _paths(tmp_path):
    return (
        tmp_path
        / "challenger_test_state.json",
        tmp_path
        / "strategy_proposal_history.json",
    )


@pytest.mark.parametrize(
    "status",
    [
        TEST_STATUS_TESTING,
        TEST_STATUS_DRAINING,
        TEST_STATUS_EVALUATION_READY,
    ],
)
def test_active_old_champion_experiment_becomes_stale(
    tmp_path,
    status,
):
    state_path, history_path = (
        _paths(
            tmp_path
        )
    )

    _write(
        state_path,
        _state(status),
    )

    _write(
        history_path,
        [_proposal()],
    )

    result = (
        reconcile_stale_active_experiment_after_promotion(
            current_champion=_champion(),
            promoted_proposal_id=(
                "proposal_promoted"
            ),
            challenger_test_state_path=(
                state_path
            ),
            proposal_history_path=(
                history_path
            ),
        )
    )

    state = _read(
        state_path
    )

    proposal = _read(
        history_path
    )[0]

    assert (
        result[
            "experiment_staleness_version"
        ]
        == EXPERIMENT_STALENESS_VERSION
    )

    assert (
        result["stale_experiment"]
        is True
    )

    assert (
        state["status"]
        == TEST_STATUS_STALE_CHAMPION
    )

    assert (
        proposal["status"]
        == PROPOSAL_STATUS_STALE_CHAMPION
    )

    for record in (
        state,
        proposal,
    ):
        assert (
            record[
                "stale_reason"
            ]
            == "champion_promoted"
        )

        assert (
            record[
                "superseded_by_champion_version"
            ]
            == "strategy_15"
        )

        assert record[
            "stale_at"
        ]

        assert (
            record[
                "automatic_promotion_allowed"
            ]
            is False
        )


def test_current_champion_active_experiment_is_untouched(
    tmp_path,
):
    state_path, history_path = (
        _paths(
            tmp_path
        )
    )

    state = _state(
        champion_version="strategy_15"
    )

    proposal = _proposal(
        champion_version="strategy_15"
    )

    _write(
        state_path,
        state,
    )

    _write(
        history_path,
        [proposal],
    )

    result = (
        reconcile_stale_active_experiment_after_promotion(
            current_champion=_champion(),
            promoted_proposal_id=(
                "proposal_promoted"
            ),
            challenger_test_state_path=(
                state_path
            ),
            proposal_history_path=(
                history_path
            ),
        )
    )

    assert (
        result["stale_experiment"]
        is False
    )

    assert (
        result["experiment_changed"]
        is False
    )

    assert (
        result["proposal_changed"]
        is False
    )

    assert (
        _read(
            state_path
        )
        == state
    )

    assert (
        _read(
            history_path
        )
        == [proposal]
    )


def test_decided_experiment_history_is_preserved(
    tmp_path,
):
    state_path, history_path = (
        _paths(
            tmp_path
        )
    )

    state = _state(
        TEST_STATUS_DECIDED
    )

    proposal = _proposal(
        status="PROMOTED"
    )

    _write(
        state_path,
        state,
    )

    _write(
        history_path,
        [proposal],
    )

    result = (
        reconcile_stale_active_experiment_after_promotion(
            current_champion=_champion(),
            promoted_proposal_id=(
                "proposal_active"
            ),
            challenger_test_state_path=(
                state_path
            ),
            proposal_history_path=(
                history_path
            ),
        )
    )

    assert (
        result[
            "decided_experiment_preserved"
        ]
        is True
    )

    assert (
        _read(
            state_path
        )
        == state
    )

    assert (
        _read(
            history_path
        )
        == [proposal]
    )


def test_reconciliation_is_restart_idempotent(
    tmp_path,
):
    state_path, history_path = (
        _paths(
            tmp_path
        )
    )

    _write(
        state_path,
        _state(),
    )

    _write(
        history_path,
        [_proposal()],
    )

    kwargs = {
        "current_champion": (
            _champion()
        ),
        "promoted_proposal_id": (
            "proposal_promoted"
        ),
        "challenger_test_state_path": (
            state_path
        ),
        "proposal_history_path": (
            history_path
        ),
    }

    first = (
        reconcile_stale_active_experiment_after_promotion(
            **kwargs
        )
    )

    state_after = (
        state_path.read_bytes()
    )

    history_after = (
        history_path.read_bytes()
    )

    second = (
        reconcile_stale_active_experiment_after_promotion(
            **kwargs
        )
    )

    assert (
        first["stale_experiment"]
        is True
    )

    assert (
        second["stale_experiment"]
        is True
    )

    assert (
        second["experiment_changed"]
        is False
    )

    assert (
        second["proposal_changed"]
        is False
    )

    assert (
        state_path.read_bytes()
        == state_after
    )

    assert (
        history_path.read_bytes()
        == history_after
    )


def test_restart_repairs_testing_proposal_after_state_was_staled(
    tmp_path,
):
    state_path, history_path = (
        _paths(
            tmp_path
        )
    )

    state = _state(
        TEST_STATUS_STALE_CHAMPION
    )

    state.update(
        {
            "stale_reason": (
                "champion_promoted"
            ),
            "superseded_by_champion_version": (
                "strategy_15"
            ),
            "stale_at": (
                "2026-09-29T04:00:00+00:00"
            ),
        }
    )

    _write(
        state_path,
        state,
    )

    _write(
        history_path,
        [_proposal()],
    )

    result = (
        reconcile_stale_active_experiment_after_promotion(
            current_champion=_champion(),
            promoted_proposal_id=(
                "proposal_promoted"
            ),
            challenger_test_state_path=(
                state_path
            ),
            proposal_history_path=(
                history_path
            ),
        )
    )

    proposal = _read(
        history_path
    )[0]

    assert (
        result["experiment_changed"]
        is False
    )

    assert (
        result["proposal_changed"]
        is True
    )

    assert (
        proposal["status"]
        == PROPOSAL_STATUS_STALE_CHAMPION
    )

    assert (
        proposal["stale_at"]
        == state["stale_at"]
    )


def test_missing_state_with_stale_testing_proposal_fails_closed(
    tmp_path,
):
    state_path, history_path = (
        _paths(
            tmp_path
        )
    )

    history = [
        _proposal()
    ]

    _write(
        history_path,
        history,
    )

    with pytest.raises(
        ExperimentStalenessError,
        match=(
            "stale TESTING proposal "
            "exists without"
        ),
    ):
        reconcile_stale_active_experiment_after_promotion(
            current_champion=_champion(),
            promoted_proposal_id=(
                "proposal_promoted"
            ),
            challenger_test_state_path=(
                state_path
            ),
            proposal_history_path=(
                history_path
            ),
        )

    assert not state_path.exists()

    assert (
        _read(
            history_path
        )
        == history
    )


def test_identity_mismatch_fails_before_write(
    tmp_path,
):
    state_path, history_path = (
        _paths(
            tmp_path
        )
    )

    state = _state()

    history = [
        _proposal(
            test_id="different_test"
        )
    ]

    _write(
        state_path,
        state,
    )

    _write(
        history_path,
        history,
    )

    before_state = (
        state_path.read_bytes()
    )

    before_history = (
        history_path.read_bytes()
    )

    with pytest.raises(
        ExperimentStalenessError,
        match="test identity mismatch",
    ):
        reconcile_stale_active_experiment_after_promotion(
            current_champion=_champion(),
            promoted_proposal_id=(
                "proposal_promoted"
            ),
            challenger_test_state_path=(
                state_path
            ),
            proposal_history_path=(
                history_path
            ),
        )

    assert (
        state_path.read_bytes()
        == before_state
    )

    assert (
        history_path.read_bytes()
        == before_history
    )


def test_promoted_proposal_cannot_still_own_active_experiment(
    tmp_path,
):
    state_path, history_path = (
        _paths(
            tmp_path
        )
    )

    _write(
        state_path,
        _state(),
    )

    _write(
        history_path,
        [_proposal()],
    )

    with pytest.raises(
        ExperimentStalenessError,
        match=(
            "Promoted proposal cannot "
            "still own"
        ),
    ):
        reconcile_stale_active_experiment_after_promotion(
            current_champion=_champion(),
            promoted_proposal_id=(
                "proposal_active"
            ),
            challenger_test_state_path=(
                state_path
            ),
            proposal_history_path=(
                history_path
            ),
        )


def test_runtime_baseline_guards_block_changed_champion(
    monkeypatch,
):
    from python import challenger_testing

    monkeypatch.setattr(
        challenger_testing,
        "load_champion_config",
        lambda: _champion(),
    )

    with pytest.raises(
        RuntimeError,
        match=(
            "Cannot start Challenger test "
            "against a stale Champion"
        ),
    ):
        challenger_testing.validate_requested_champion_version(
            "strategy_14"
        )

    with pytest.raises(
        RuntimeError,
        match=(
            "Champion changed during an "
            "active Challenger test"
        ),
    ):
        challenger_testing.validate_champion_baseline_snapshot(
            _state()
        )

    challenger_testing.validate_champion_baseline_snapshot(
        _state(
            TEST_STATUS_STALE_CHAMPION
        )
    )


def test_stale_runtime_state_cannot_progress(
    monkeypatch,
):
    from python import challenger_testing

    state = _state(
        TEST_STATUS_STALE_CHAMPION
    )

    monkeypatch.setattr(
        challenger_testing,
        "load_challenger_test_state",
        lambda: dict(state),
    )

    assert (
        challenger_testing
        .record_challenger_observations(
            []
        )
        is None
    )

    drained = (
        challenger_testing
        .update_challenger_drain_state(
            {},
            {},
        )
    )

    assert (
        drained["status"]
        == TEST_STATUS_STALE_CHAMPION
    )

    assert (
        challenger_testing
        .finalize_challenger_test_if_ready(
            {},
            {},
        )
        is None
    )

    assert (
        challenger_testing
        .decide_challenger_test_if_ready()
        is None
    )


def test_missing_canonical_champion_preserves_compatibility(
    monkeypatch,
):
    from python import challenger_testing

    monkeypatch.setattr(
        challenger_testing,
        "load_champion_config",
        lambda: None,
    )

    challenger_testing.validate_requested_champion_version(
        "strategy_14"
    )

    challenger_testing.validate_champion_baseline_snapshot(
        _state()
    )


def test_transaction_wires_normal_and_replay_reconciliation():
    from python.champion_promotion_transaction import (
        execute_atomic_champion_promotion,
    )

    signature = inspect.signature(
        execute_atomic_champion_promotion
    )

    source = inspect.getsource(
        execute_atomic_champion_promotion
    )

    assert (
        "challenger_test_state_path"
        in signature.parameters
    )

    assert (
        source.count(
            "reconcile_stale_active_experiment_after_promotion("
        )
        == 2
    )


def test_safety_flags_remain_fail_closed(
    tmp_path,
):
    state_path, history_path = (
        _paths(
            tmp_path
        )
    )

    _write(
        state_path,
        _state(),
    )

    _write(
        history_path,
        [_proposal()],
    )

    result = (
        reconcile_stale_active_experiment_after_promotion(
            current_champion=_champion(),
            promoted_proposal_id=(
                "proposal_promoted"
            ),
            challenger_test_state_path=(
                state_path
            ),
            proposal_history_path=(
                history_path
            ),
        )
    )

    assert (
        result[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )

    assert (
        result[
            "unattended_promotion_allowed"
        ]
        is False
    )

    assert (
        result[
            "real_money_execution_allowed"
        ]
        is False
    )

    assert (
        result[
            "automatic_rollback_allowed"
        ]
        is False
    )
