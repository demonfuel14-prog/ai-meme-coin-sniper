import json

import pytest

from python import challenger_testing
from python.experiment_queue import (
    EXPERIMENT_QUEUE_VERSION,
    ChallengerExperimentQueueError,
    build_experiment_queue,
)


def _proposal(
    proposal_id,
    created_at,
    status="PROPOSED",
    champion_version="strategy_14",
):
    proposal = {
        "proposal_id": proposal_id,
        "created_at": created_at,
        "status": status,
        "champion_version": champion_version,
        "proposed_challenger_version": (
            f"{champion_version}_candidate"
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

    if status == "TESTING":
        proposal["test_id"] = (
            f"test_{proposal_id}"
        )
        proposal["testing_started_at"] = (
            "2026-09-29T01:00:00+00:00"
        )

    return proposal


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


def _prepare(
    tmp_path,
    monkeypatch,
    history,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    state_path = (
        tmp_path
        / "challenger_test_state.json"
    )

    _write_json(
        proposal_path,
        history,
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


def _active_state(proposal):
    return {
        "test_id": f"test_{proposal['proposal_id']}",
        "proposal_id": proposal["proposal_id"],
        "status": "TESTING",
        "started_at": (
            "2026-09-29T01:00:00+00:00"
        ),
        "champion_version": (
            proposal["champion_version"]
        ),
        "challenger_version": (
            proposal[
                "proposed_challenger_version"
            ]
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
        "observations": 12,
        "champion_passes": 8,
        "challenger_passes": 7,
        "agreements": 10,
        "differences": 2,
        "ready_for_evaluation": False,
        "automatic_promotion_allowed": False,
    }


def test_empty_queue():
    queue = build_experiment_queue(
        [],
        "strategy_14",
    )

    assert (
        queue["queue_version"]
        == EXPERIMENT_QUEUE_VERSION
    )
    assert queue["queued_count"] == 0
    assert queue["next_proposal_id"] is None
    assert queue["active_proposal_id"] is None


def test_queue_orders_oldest_first():
    history = [
        _proposal(
            "proposal_new",
            "2026-09-29T02:00:00+00:00",
        ),
        _proposal(
            "proposal_old",
            "2026-09-29T01:00:00+00:00",
        ),
    ]

    queue = build_experiment_queue(
        history,
        "strategy_14",
    )

    assert queue[
        "queued_proposal_ids"
    ] == [
        "proposal_old",
        "proposal_new",
    ]

    assert (
        queue["next_proposal_id"]
        == "proposal_old"
    )


def test_queue_tie_breaks_by_proposal_id():
    history = [
        _proposal(
            "proposal_b",
            "2026-09-29T01:00:00+00:00",
        ),
        _proposal(
            "proposal_a",
            "2026-09-29T01:00:00+00:00",
        ),
    ]

    queue = build_experiment_queue(
        history,
        "strategy_14",
    )

    assert queue[
        "queued_proposal_ids"
    ] == [
        "proposal_a",
        "proposal_b",
    ]


def test_terminal_proposals_are_not_queued():
    history = [
        _proposal(
            "proposal_rejected",
            "2026-09-29T00:00:00+00:00",
            status="REJECTED",
        ),
        _proposal(
            "proposal_waiting",
            "2026-09-29T01:00:00+00:00",
        ),
    ]

    queue = build_experiment_queue(
        history,
        "strategy_14",
    )

    assert queue[
        "queued_proposal_ids"
    ] == [
        "proposal_waiting",
    ]


def test_active_test_occupies_single_slot():
    active = _proposal(
        "proposal_active",
        "2026-09-29T00:00:00+00:00",
        status="TESTING",
    )

    waiting = _proposal(
        "proposal_waiting",
        "2026-09-29T01:00:00+00:00",
    )

    queue = build_experiment_queue(
        [waiting, active],
        "strategy_14",
    )

    assert (
        queue["active_proposal_id"]
        == "proposal_active"
    )

    assert queue[
        "queued_proposal_ids"
    ] == [
        "proposal_waiting",
    ]


def test_multiple_testing_experiments_fail_closed():
    history = [
        _proposal(
            "proposal_a",
            "2026-09-29T00:00:00+00:00",
            status="TESTING",
        ),
        _proposal(
            "proposal_b",
            "2026-09-29T01:00:00+00:00",
            status="TESTING",
        ),
    ]

    with pytest.raises(
        ChallengerExperimentQueueError
    ):
        build_experiment_queue(
            history,
            "strategy_14",
        )


def test_other_champion_cannot_take_active_slot():
    history = [
        _proposal(
            "proposal_other",
            "2026-09-29T00:00:00+00:00",
            status="TESTING",
            champion_version="strategy_13",
        ),
    ]

    with pytest.raises(
        ChallengerExperimentQueueError
    ):
        build_experiment_queue(
            history,
            "strategy_14",
        )


def test_start_selects_oldest_queued_proposal(
    tmp_path,
    monkeypatch,
):
    newer = _proposal(
        "proposal_new",
        "2026-09-29T02:00:00+00:00",
    )

    older = _proposal(
        "proposal_old",
        "2026-09-29T01:00:00+00:00",
    )

    proposal_path, _ = _prepare(
        tmp_path,
        monkeypatch,
        [newer, older],
    )

    state = (
        challenger_testing
        .start_challenger_test(
            "strategy_14"
        )
    )

    assert state is not None
    assert (
        state["proposal_id"]
        == "proposal_old"
    )

    history = json.loads(
        proposal_path.read_text(
            encoding="utf-8"
        )
    )

    statuses = {
        item["proposal_id"]: item["status"]
        for item in history
    }

    assert (
        statuses["proposal_old"]
        == "TESTING"
    )

    assert (
        statuses["proposal_new"]
        == "PROPOSED"
    )


def test_restart_keeps_waiting_proposal_queued(
    tmp_path,
    monkeypatch,
):
    first = _proposal(
        "proposal_first",
        "2026-09-29T01:00:00+00:00",
    )

    second = _proposal(
        "proposal_second",
        "2026-09-29T02:00:00+00:00",
    )

    proposal_path, _ = _prepare(
        tmp_path,
        monkeypatch,
        [first, second],
    )

    original = (
        challenger_testing
        .start_challenger_test(
            "strategy_14"
        )
    )

    restarted = (
        challenger_testing
        .start_challenger_test(
            "strategy_14"
        )
    )

    assert restarted is not None
    assert (
        restarted["test_id"]
        == original["test_id"]
    )

    history = json.loads(
        proposal_path.read_text(
            encoding="utf-8"
        )
    )

    statuses = {
        item["proposal_id"]: item["status"]
        for item in history
    }

    assert (
        statuses["proposal_first"]
        == "TESTING"
    )

    assert (
        statuses["proposal_second"]
        == "PROPOSED"
    )


def test_state_first_recovery_owns_slot(
    tmp_path,
    monkeypatch,
):
    older = _proposal(
        "proposal_old",
        "2026-09-29T01:00:00+00:00",
    )

    recovering = _proposal(
        "proposal_recover",
        "2026-09-29T02:00:00+00:00",
    )

    proposal_path, state_path = _prepare(
        tmp_path,
        monkeypatch,
        [older, recovering],
    )

    state = _active_state(
        recovering
    )

    _write_json(
        state_path,
        state,
    )

    recovered = (
        challenger_testing
        .start_challenger_test(
            "strategy_14"
        )
    )

    assert recovered is not None

    assert (
        recovered["proposal_id"]
        == "proposal_recover"
    )

    history = json.loads(
        proposal_path.read_text(
            encoding="utf-8"
        )
    )

    statuses = {
        item["proposal_id"]: item["status"]
        for item in history
    }

    assert (
        statuses["proposal_recover"]
        == "TESTING"
    )

    assert (
        statuses["proposal_old"]
        == "PROPOSED"
    )
