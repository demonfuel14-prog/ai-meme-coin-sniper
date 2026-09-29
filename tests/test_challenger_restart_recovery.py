import json

import pytest

from python import challenger_testing
from python.experiment_contract import (
    AUTOMATIC_PROMOTION_ALLOWED,
    DECISION_ACCEPTED,
    DECISION_REJECTED,
    PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION,
    PROPOSAL_STATUS_PROPOSED,
    PROPOSAL_STATUS_REJECTED,
    PROPOSAL_STATUS_TESTING,
    TEST_STATUS_DECIDED,
    TEST_STATUS_TESTING,
)


TEST_ID = "challenger_test_restart"
PROPOSAL_ID = "proposal_restart"


def _write_json(path, data):
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            data,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def _proposal(
    status=PROPOSAL_STATUS_PROPOSED,
):
    proposal = {
        "proposal_id": PROPOSAL_ID,
        "created_at": (
            "2026-09-29T00:00:00+00:00"
        ),
        "status": status,
        "champion_version": "strategy_14",
        "proposed_challenger_version": (
            "strategy_14_candidate"
        ),
        "current_parameters": {
            "score_threshold": 65,
            "stop_loss_pct": 7.5,
            "take_profit_pct": 20.0,
        },
        "proposed_parameters": {
            "score_threshold": 70,
        },
        "automatic_promotion_allowed": False,
    }

    if status == PROPOSAL_STATUS_TESTING:
        proposal["test_id"] = TEST_ID
        proposal["testing_started_at"] = (
            "2026-09-29T00:01:00+00:00"
        )

    return proposal


def _state(
    *,
    proposal_id=PROPOSAL_ID,
    status=TEST_STATUS_TESTING,
):
    return {
        "test_id": TEST_ID,
        "proposal_id": proposal_id,
        "status": status,
        "started_at": (
            "2026-09-29T00:01:00+00:00"
        ),
        "champion_version": "strategy_14",
        "challenger_version": (
            "strategy_14_candidate"
        ),
        "champion_parameters": {
            "score_threshold": 65,
            "stop_loss_pct": 7.5,
            "take_profit_pct": 20.0,
        },
        "challenger_parameters": {
            "score_threshold": 70,
            "stop_loss_pct": 7.5,
            "take_profit_pct": 20.0,
        },
        "execution_model": (
            challenger_testing
            .get_execution_model_config()
        ),
        "minimum_observations": 100,
        "observations": 37,
        "champion_passes": 20,
        "challenger_passes": 18,
        "agreements": 30,
        "differences": 7,
        "ready_for_evaluation": False,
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

    experiment_history_path = (
        tmp_path
        / "experiment_history.json"
    )

    results_dir = (
        tmp_path
        / "challenger_test_results"
    )

    results_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    _write_json(
        proposal_path,
        [proposal],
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

    monkeypatch.setattr(
        challenger_testing,
        "EXPERIMENT_HISTORY_PATH",
        experiment_history_path,
    )

    monkeypatch.setattr(
        challenger_testing,
        "CHALLENGER_TEST_RESULTS_DIR",
        results_dir,
    )

    return (
        proposal_path,
        state_path,
        experiment_history_path,
    )


def test_recovers_state_first_start_crash(
    tmp_path,
    monkeypatch,
):
    (
        proposal_path,
        state_path,
        _,
    ) = _prepare(
        tmp_path,
        monkeypatch,
        _proposal(),
    )

    original_state = _state()

    _write_json(
        state_path,
        original_state,
    )

    recovered = (
        challenger_testing
        .recover_challenger_start_state(
            "strategy_14"
        )
    )

    assert recovered is not None
    assert recovered["test_id"] == TEST_ID
    assert recovered["observations"] == 37

    history = json.loads(
        proposal_path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        history[0]["status"]
        == PROPOSAL_STATUS_TESTING
    )

    assert history[0]["test_id"] == TEST_ID

    assert (
        history[0][
            "automatic_promotion_allowed"
        ]
        is AUTOMATIC_PROMOTION_ALLOWED
    )


def test_restart_preserves_existing_progress(
    tmp_path,
    monkeypatch,
):
    _, state_path, _ = _prepare(
        tmp_path,
        monkeypatch,
        _proposal(
            PROPOSAL_STATUS_TESTING
        ),
    )

    existing_state = _state()

    _write_json(
        state_path,
        existing_state,
    )

    recovered = (
        challenger_testing
        .start_challenger_test(
            "strategy_14"
        )
    )

    assert recovered is not None
    assert recovered["test_id"] == TEST_ID
    assert recovered["observations"] == 37
    assert recovered["differences"] == 7

    persisted = json.loads(
        state_path.read_text(
            encoding="utf-8"
        )
    )

    assert persisted == existing_state


def test_testing_proposal_without_state_fails_closed(
    tmp_path,
    monkeypatch,
):
    _prepare(
        tmp_path,
        monkeypatch,
        _proposal(
            PROPOSAL_STATUS_TESTING
        ),
    )

    with pytest.raises(
        challenger_testing
        .ChallengerExperimentRecoveryError
    ):
        challenger_testing.start_challenger_test(
            "strategy_14"
        )


def test_mismatched_active_state_fails_closed(
    tmp_path,
    monkeypatch,
):
    _, state_path, _ = _prepare(
        tmp_path,
        monkeypatch,
        _proposal(),
    )

    _write_json(
        state_path,
        _state(
            proposal_id="different_proposal"
        ),
    )

    with pytest.raises(
        challenger_testing
        .ChallengerExperimentRecoveryError
    ):
        challenger_testing.start_challenger_test(
            "strategy_14"
        )


def test_new_test_persists_state_before_proposal(
    tmp_path,
    monkeypatch,
):
    (
        proposal_path,
        state_path,
        _,
    ) = _prepare(
        tmp_path,
        monkeypatch,
        _proposal(),
    )

    writes = []

    original_save = (
        challenger_testing._save_json
    )

    def track_save(path, data):
        writes.append(path)

        return original_save(
            path,
            data,
        )

    monkeypatch.setattr(
        challenger_testing,
        "_save_json",
        track_save,
    )

    state = (
        challenger_testing
        .start_challenger_test(
            "strategy_14"
        )
    )

    assert state is not None

    assert writes[0] == state_path
    assert writes[1] == proposal_path

    assert state_path.exists()

    history = json.loads(
        proposal_path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        history[0]["status"]
        == PROPOSAL_STATUS_TESTING
    )


def test_decided_restart_repairs_proposal_and_history(
    tmp_path,
    monkeypatch,
):
    (
        proposal_path,
        state_path,
        experiment_history_path,
    ) = _prepare(
        tmp_path,
        monkeypatch,
        _proposal(
            PROPOSAL_STATUS_TESTING
        ),
    )

    state = _state(
        status=TEST_STATUS_DECIDED
    )

    state["decision"] = DECISION_REJECTED
    state["decided_at"] = (
        "2026-09-29T01:00:00+00:00"
    )

    _write_json(
        state_path,
        state,
    )

    result_path = (
        challenger_testing
        .get_challenger_test_result_path(
            TEST_ID
        )
    )

    result = {
        "test_id": TEST_ID,
        "proposal_id": PROPOSAL_ID,
        "status": TEST_STATUS_DECIDED,
        "decision": DECISION_REJECTED,
        "decided_at": (
            "2026-09-29T01:00:00+00:00"
        ),
        "automatic_promotion_allowed": False,
    }

    _write_json(
        result_path,
        result,
    )

    recovered = (
        challenger_testing
        .recover_decided_experiment_history()
    )

    assert recovered is True

    proposals = json.loads(
        proposal_path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        proposals[0]["status"]
        == PROPOSAL_STATUS_REJECTED
    )

    assert (
        proposals[0]["decision"]
        == DECISION_REJECTED
    )

    history = json.loads(
        experiment_history_path.read_text(
            encoding="utf-8"
        )
    )

    assert len(history) == 1
    assert history[0]["test_id"] == TEST_ID

    # Recovery is idempotent.
    assert (
        challenger_testing
        .recover_decided_experiment_history()
        is False
    )


def test_accepted_recovery_never_auto_promotes(
    tmp_path,
    monkeypatch,
):
    (
        proposal_path,
        state_path,
        _,
    ) = _prepare(
        tmp_path,
        monkeypatch,
        _proposal(
            PROPOSAL_STATUS_TESTING
        ),
    )

    state = _state(
        status=TEST_STATUS_DECIDED
    )

    state["decision"] = DECISION_ACCEPTED
    state["decided_at"] = (
        "2026-09-29T02:00:00+00:00"
    )

    _write_json(
        state_path,
        state,
    )

    result_path = (
        challenger_testing
        .get_challenger_test_result_path(
            TEST_ID
        )
    )

    _write_json(
        result_path,
        {
            "test_id": TEST_ID,
            "proposal_id": PROPOSAL_ID,
            "status": TEST_STATUS_DECIDED,
            "decision": DECISION_ACCEPTED,
            "decided_at": (
                "2026-09-29T02:00:00+00:00"
            ),
            "automatic_promotion_allowed": False,
        },
    )

    assert (
        challenger_testing
        .recover_decided_experiment_history()
        is True
    )

    proposals = json.loads(
        proposal_path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        proposals[0]["status"]
        == PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION
    )

    assert (
        proposals[0][
            "automatic_promotion_allowed"
        ]
        is False
    )
