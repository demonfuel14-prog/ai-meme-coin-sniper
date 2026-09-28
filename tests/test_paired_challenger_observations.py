import json

from python import challenger_testing
from python.experiment_contract import (
    TEST_STATUS_DRAINING,
    TEST_STATUS_TESTING,
)


def _prepare_observation_test(
    tmp_path,
    monkeypatch,
    *,
    minimum_observations=100,
):
    state_path = (
        tmp_path
        / "challenger_test_state.json"
    )

    observation_path = (
        tmp_path
        / "observations.json"
    )

    state = {
        "test_id": "paired_test_1",
        "status": TEST_STATUS_TESTING,
        "champion_parameters": {
            "score_threshold": 65,
        },
        "challenger_parameters": {
            "score_threshold": 75,
        },
        "minimum_observations": (
            minimum_observations
        ),
        "observations": 0,
        "champion_passes": 0,
        "challenger_passes": 0,
        "agreements": 0,
        "differences": 0,
        "ready_for_evaluation": False,
        "automatic_promotion_allowed": False,
    }

    state_path.write_text(
        json.dumps(state, indent=2),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        challenger_testing,
        "CHALLENGER_TEST_STATE_PATH",
        state_path,
    )

    monkeypatch.setattr(
        challenger_testing,
        "get_challenger_observation_path",
        lambda test_id: observation_path,
    )

    return state_path, observation_path

def test_one_token_creates_one_paired_observation(
    tmp_path,
    monkeypatch,
):
    _, observation_path = (
        _prepare_observation_test(
            tmp_path,
            monkeypatch,
        )
    )

    result = (
        challenger_testing
        .record_challenger_observations(
            [
                {
                    "address": "token-a",
                    "symbol": "AAA",
                    "score": 70,
                },
            ]
        )
    )

    history = json.loads(
        observation_path.read_text(
            encoding="utf-8"
        )
    )

    assert result["added"] == 1
    assert result["admitted_addresses"] == [
        "token-a",
    ]

    assert len(history) == 1

    observation = history[0]

    assert observation["test_id"] == (
        "paired_test_1"
    )
    assert observation["token_address"] == (
        "token-a"
    )
    assert observation["score"] == 70

    assert observation["champion_threshold"] == 65
    assert observation["challenger_threshold"] == 75

    assert observation["champion_passed"] is True
    assert observation["challenger_passed"] is False
    assert observation["agreement"] is False

def test_duplicate_token_in_same_batch_is_recorded_once(
    tmp_path,
    monkeypatch,
):
    _, observation_path = (
        _prepare_observation_test(
            tmp_path,
            monkeypatch,
        )
    )

    result = (
        challenger_testing
        .record_challenger_observations(
            [
                {
                    "address": "token-a",
                    "symbol": "AAA",
                    "score": 70,
                },
                {
                    "address": "token-a",
                    "symbol": "AAA",
                    "score": 80,
                },
            ]
        )
    )

    history = json.loads(
        observation_path.read_text(
            encoding="utf-8"
        )
    )

    assert result["added"] == 1
    assert len(history) == 1
    assert history[0]["score"] == 70

def test_persisted_token_is_not_recorded_again(
    tmp_path,
    monkeypatch,
):
    _, observation_path = (
        _prepare_observation_test(
            tmp_path,
            monkeypatch,
        )
    )

    token = {
        "address": "token-a",
        "symbol": "AAA",
        "score": 70,
    }

    first = (
        challenger_testing
        .record_challenger_observations(
            [token]
        )
    )

    second = (
        challenger_testing
        .record_challenger_observations(
            [token]
        )
    )

    history = json.loads(
        observation_path.read_text(
            encoding="utf-8"
        )
    )

    assert first["added"] == 1
    assert second["added"] == 0
    assert len(history) == 1
    assert second["observations"] == 1

def test_minimum_sample_freezes_paired_collection(
    tmp_path,
    monkeypatch,
):
    state_path, observation_path = (
        _prepare_observation_test(
            tmp_path,
            monkeypatch,
            minimum_observations=2,
        )
    )

    result = (
        challenger_testing
        .record_challenger_observations(
            [
                {
                    "address": "token-a",
                    "score": 60,
                },
                {
                    "address": "token-b",
                    "score": 70,
                },
                {
                    "address": "token-c",
                    "score": 80,
                },
            ]
        )
    )

    history = json.loads(
        observation_path.read_text(
            encoding="utf-8"
        )
    )

    state = json.loads(
        state_path.read_text(
            encoding="utf-8"
        )
    )

    assert result["added"] == 2
    assert result["observations"] == 2
    assert len(history) == 2

    assert state["observations"] == 2
    assert state["ready_for_evaluation"] is True
    assert state["observation_sample_frozen"] is True
    assert state["status"] == TEST_STATUS_DRAINING