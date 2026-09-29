import json

from python import challenger_testing
from python.experiment_contract import (
    DECISION_ACCEPTED,
    DECISION_REJECTED,
    PROMOTION_STATUS_NOT_APPLICABLE,
    PROMOTION_STATUS_PENDING_MANUAL,
    TEST_STATUS_DECIDED,
    TEST_STATUS_EVALUATION_READY,
)


def _comparison(
    *,
    challenger_beats_champion,
    champion_pnl=10.0,
    challenger_pnl=12.0,
    champion_drawdown=5.0,
    challenger_drawdown=4.0,
    interval_upper=5.0,
):
    return {
        "challenger_beats_champion": (
            challenger_beats_champion
        ),
        "statistical_evidence": {
            "mean_pnl_confidence_interval": {
                "available": True,
                "upper_usd": interval_upper,
            }
        },
        "performance_metrics": {
            "champion": {
                "total_pnl_usd": champion_pnl,
                "max_drawdown_usd": champion_drawdown,
            },
            "challenger": {
                "total_pnl_usd": challenger_pnl,
                "max_drawdown_usd": challenger_drawdown,
            },
        },
    }


def _prepare_ready_experiment(
    tmp_path,
    monkeypatch,
    *,
    comparison,
    evidence_ready=True,
):
    state_path = (
        tmp_path
        / "challenger_test_state.json"
    )

    results_dir = (
        tmp_path
        / "challenger_test_results"
    )

    history_path = (
        tmp_path
        / "experiment_history.json"
    )

    results_dir.mkdir()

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

    monkeypatch.setattr(
        challenger_testing,
        "EXPERIMENT_HISTORY_PATH",
        history_path,
    )

    test_id = "step10_rejection_test"

    state = {
        "test_id": test_id,
        "proposal_id": None,
        "status": TEST_STATUS_EVALUATION_READY,
        "automatic_promotion_allowed": False,
    }

    state_path.write_text(
        json.dumps(state),
        encoding="utf-8",
    )

    result_path = (
        challenger_testing
        .get_challenger_test_result_path(
            test_id
        )
    )

    result = {
        "test_id": test_id,
        "proposal_id": None,
        "status": TEST_STATUS_EVALUATION_READY,
        "decision": "PENDING",
        "automatic_promotion_allowed": False,
        "evidence_requirements": {
            "ready": evidence_ready,
        },
        "comparison": comparison,
    }

    result_path.write_text(
        json.dumps(result),
        encoding="utf-8",
    )

    return (
        state_path,
        result_path,
    )


def test_automatic_rejection_vetoes_comparison_win(
    tmp_path,
    monkeypatch,
):
    state_path, result_path = (
        _prepare_ready_experiment(
            tmp_path,
            monkeypatch,
            comparison=_comparison(
                challenger_beats_champion=True,
                champion_pnl=10.0,
                challenger_pnl=8.0,
                champion_drawdown=5.0,
                challenger_drawdown=7.0,
            ),
        )
    )

    result = (
        challenger_testing
        .decide_challenger_test_if_ready()
    )

    assert result is not None
    assert result["status"] == TEST_STATUS_DECIDED
    assert result["decision"] == DECISION_REJECTED

    assert (
        result["promotion_status"]
        == PROMOTION_STATUS_NOT_APPLICABLE
    )

    assert (
        result["automatic_promotion_allowed"]
        is False
    )

    rejection = result["rejection_rules"]

    assert rejection["automatic_rejection"] is True

    assert (
        "risk_return_regression"
        in rejection["rejection_reasons"]
    )

    persisted_state = json.loads(
        state_path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        persisted_state["decision"]
        == DECISION_REJECTED
    )

    assert (
        persisted_state[
            "rejection_rules"
        ][
            "automatic_rejection"
        ]
        is True
    )

    persisted_result = json.loads(
        result_path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        persisted_result["decision"]
        == DECISION_REJECTED
    )


def test_no_rejection_does_not_independently_accept(
    tmp_path,
    monkeypatch,
):
    _prepare_ready_experiment(
        tmp_path,
        monkeypatch,
        comparison=_comparison(
            challenger_beats_champion=False,
        ),
    )

    result = (
        challenger_testing
        .decide_challenger_test_if_ready()
    )

    assert result is not None

    assert result["decision"] == DECISION_REJECTED

    assert (
        result["rejection_rules"][
            "automatic_rejection"
        ]
        is False
    )


def test_comparison_win_without_rejection_stays_manual(
    tmp_path,
    monkeypatch,
):
    _prepare_ready_experiment(
        tmp_path,
        monkeypatch,
        comparison=_comparison(
            challenger_beats_champion=True,
        ),
    )

    result = (
        challenger_testing
        .decide_challenger_test_if_ready()
    )

    assert result is not None
    assert result["decision"] == DECISION_ACCEPTED

    assert (
        result["promotion_status"]
        == PROMOTION_STATUS_PENDING_MANUAL
    )

    assert (
        result["automatic_promotion_allowed"]
        is False
    )

    assert (
        result["rejection_rules"][
            "automatic_rejection"
        ]
        is False
    )


def test_decision_refuses_unready_evidence(
    tmp_path,
    monkeypatch,
):
    state_path, result_path = (
        _prepare_ready_experiment(
            tmp_path,
            monkeypatch,
            comparison=_comparison(
                challenger_beats_champion=True,
            ),
            evidence_ready=False,
        )
    )

    result = (
        challenger_testing
        .decide_challenger_test_if_ready()
    )

    assert result is None

    persisted_state = json.loads(
        state_path.read_text(
            encoding="utf-8"
        )
    )

    persisted_result = json.loads(
        result_path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        persisted_state["status"]
        == TEST_STATUS_EVALUATION_READY
    )

    assert (
        persisted_result["status"]
        == TEST_STATUS_EVALUATION_READY
    )

    assert (
        persisted_result["decision"]
        == "PENDING"
    )
