import json

from python import challenger_testing

from python.experiment_evidence_requirements import (
    EXPERIMENT_EVIDENCE_REQUIREMENTS_VERSION,
    MIN_CLOSED_TRADES_PER_ARM,
    MIN_EXPERIMENT_OBSERVATIONS,
    assess_experiment_evidence_requirements,
)


def _summary(trade_count):
    return {
        "closed_trades": [
            {
                "realized_pnl_usd": (
                    1.0
                    if index % 2 == 0
                    else -0.5
                )
            }
            for index in range(trade_count)
        ]
    }


def _assess(
    *,
    observations=100,
    frozen=True,
    drain_complete=True,
    champion_trades=10,
    challenger_trades=10,
):
    return assess_experiment_evidence_requirements(
        observations=observations,
        observation_sample_frozen=frozen,
        drain_complete=drain_complete,
        champion_summary=_summary(
            champion_trades
        ),
        challenger_summary=_summary(
            challenger_trades
        ),
    )


def _prepare_finalization_state(
    tmp_path,
    monkeypatch,
    *,
    observations=100,
    frozen=True,
    drain_complete=True,
):
    state_path = (
        tmp_path
        / "challenger_test_state.json"
    )

    results_dir = (
        tmp_path
        / "challenger_test_results"
    )

    results_dir.mkdir()

    state = {
        "test_id": "step9_evidence_gate",
        "proposal_id": "proposal_step9",
        "status": "DRAINING",
        "ready_for_evaluation": True,
        "drain_complete": drain_complete,
        "observations": observations,
        "minimum_observations": 100,
        "observation_sample_frozen": frozen,
        "automatic_promotion_allowed": False,
    }

    state_path.write_text(
        json.dumps(
            state,
            indent=2,
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        challenger_testing,
        "CHALLENGER_TEST_STATE_PATH",
        state_path,
    )

    monkeypatch.setattr(
        challenger_testing,
        "CHALLENGER_TEST_RESULTS_DIR",
        results_dir,
    )

    return (
        state_path,
        results_dir,
    )


def test_finalization_stays_draining_without_minimum_trades(
    tmp_path,
    monkeypatch,
):
    state_path, results_dir = (
        _prepare_finalization_state(
            tmp_path,
            monkeypatch,
        )
    )

    result = (
        challenger_testing
        .finalize_challenger_test_if_ready(
            _summary(9),
            _summary(10),
        )
    )

    assert result is None

    persisted_state = json.loads(
        state_path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        persisted_state["status"]
        == "DRAINING"
    )

    assert (
        persisted_state[
            "evidence_ready_for_evaluation"
        ]
        is False
    )

    requirements = persisted_state[
        "evidence_requirements"
    ]

    assert requirements["ready"] is False

    assert (
        "insufficient_champion_closed_trades"
        in requirements["blocking_reasons"]
    )

    assert list(
        results_dir.glob("*.json")
    ) == []


def test_finalization_requires_and_records_minimum_evidence(
    tmp_path,
    monkeypatch,
):
    state_path, results_dir = (
        _prepare_finalization_state(
            tmp_path,
            monkeypatch,
        )
    )

    result = (
        challenger_testing
        .finalize_challenger_test_if_ready(
            _summary(10),
            _summary(10),
        )
    )

    assert result is not None
    assert result["status"] == "EVALUATION_READY"

    assert (
        result["evidence_requirements"]["ready"]
        is True
    )

    assert (
        result[
            "evidence_requirements"
        ][
            "minimum_closed_trades_per_arm"
        ]
        == 10
    )

    persisted_state = json.loads(
        state_path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        persisted_state["status"]
        == "EVALUATION_READY"
    )

    assert (
        persisted_state[
            "evidence_ready_for_evaluation"
        ]
        is True
    )

    result_files = list(
        results_dir.glob("*.json")
    )

    assert len(result_files) == 1


def test_evidence_requirement_contract():
    assert (
        EXPERIMENT_EVIDENCE_REQUIREMENTS_VERSION
        == "experiment_evidence_requirements_v1"
    )
    assert MIN_EXPERIMENT_OBSERVATIONS == 100
    assert MIN_CLOSED_TRADES_PER_ARM == 10


def test_exact_minimum_evidence_is_ready():
    result = _assess()

    assert result["ready"] is True
    assert result["observations"] == 100
    assert result["minimum_observations"] == 100
    assert result["champion_closed_trades"] == 10
    assert result["challenger_closed_trades"] == 10

    assert (
        result["minimum_closed_trades_per_arm"]
        == 10
    )

    assert (
        result["statistical_interval_available"]
        is True
    )

    assert result["blocking_reasons"] == []


def test_observation_minimum_is_required():
    result = _assess(
        observations=99,
    )

    assert result["ready"] is False
    assert result["blocking_reasons"] == [
        "minimum_observations_not_met"
    ]


def test_champion_trade_minimum_is_required():
    result = _assess(
        champion_trades=9,
    )

    assert result["ready"] is False
    assert (
        "insufficient_champion_closed_trades"
        in result["blocking_reasons"]
    )
    assert (
        "insufficient_challenger_closed_trades"
        not in result["blocking_reasons"]
    )


def test_challenger_trade_minimum_is_required():
    result = _assess(
        challenger_trades=9,
    )

    assert result["ready"] is False
    assert (
        "insufficient_challenger_closed_trades"
        in result["blocking_reasons"]
    )
    assert (
        "insufficient_champion_closed_trades"
        not in result["blocking_reasons"]
    )


def test_sample_must_be_frozen():
    result = _assess(
        frozen=False,
    )

    assert result["ready"] is False
    assert result["blocking_reasons"] == [
        "observation_sample_not_frozen"
    ]


def test_drain_must_be_complete():
    result = _assess(
        drain_complete=False,
    )

    assert result["ready"] is False
    assert result["blocking_reasons"] == [
        "drain_not_complete"
    ]


def test_gate_reports_all_blocking_reasons():
    result = _assess(
        observations=50,
        frozen=False,
        drain_complete=False,
        champion_trades=1,
        challenger_trades=0,
    )

    assert result["ready"] is False

    assert result["blocking_reasons"] == [
        "minimum_observations_not_met",
        "observation_sample_not_frozen",
        "drain_not_complete",
        "insufficient_champion_closed_trades",
        "insufficient_challenger_closed_trades",
        "statistical_interval_unavailable",
    ]
