from copy import deepcopy
from pathlib import Path

import dashboard


EXPECTED_TOP_LEVEL_KEYS = {
    "available",
    "evaluation_count",
    "history_id",
    "recorded_at",
    "champion_version",
    "current_parameters",
    "selection_dataset_fingerprint",
    "result",
    "proposal_id",
    "evidence",
}

EXPECTED_EVIDENCE_KEYS = {
    "version",
    "ready",
    "development_rows",
    "champion_rows",
    "usable_outcome_rows",
    "wins",
    "losses",
    "breakevens",
    "invalid_outcome_rows",
    "minimum_champion_development_rows",
    "minimum_usable_outcome_rows",
    "minimum_win_rows",
    "minimum_loss_rows",
    "blocking_reasons",
}


def _evidence(
    *,
    ready=True,
    fingerprint="a" * 64,
):
    return {
        "version": "proposal_evidence_v1",
        "ready": ready,
        "champion_version": "strategy_14",
        "development_rows": 65,
        "champion_rows": 65,
        "usable_outcome_rows": 65,
        "wins": 15,
        "losses": 50,
        "breakevens": 0,
        "invalid_outcome_rows": 0,
        "minimum_champion_development_rows": 25,
        "minimum_usable_outcome_rows": 25,
        "minimum_win_rows": 5,
        "minimum_loss_rows": 5,
        "selection_dataset_fingerprint": fingerprint,
        "blocking_reasons": (
            []
            if ready
            else [
                "Insufficient current-Champion "
                "development evidence."
            ]
        ),
    }


def _record(
    *,
    history_id="learning_test",
    recorded_at="2026-09-28T08:00:00+00:00",
    result="PROPOSAL_CREATED",
    proposal_id="proposal_test",
    fingerprint="a" * 64,
):
    return {
        "version": "learning_history_v1",
        "history_id": history_id,
        "recorded_at": recorded_at,
        "champion_version": "strategy_14",
        "current_parameters": {
            "score_threshold": 65,
            "stop_loss_pct": 7.5,
            "take_profit_pct": 20.0,
        },
        "selection_dataset_fingerprint": fingerprint,
        "proposal_evidence": _evidence(
            fingerprint=fingerprint,
        ),
        "result": result,
        "proposal_id": proposal_id,
    }


def test_dashboard_imports_learning_history_read_api():
    source = Path(
        "dashboard.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    assert (
        "from python.learning_history import"
        in source
    )
    assert "load_learning_history" in source
    assert (
        "LearningHistoryPersistenceError"
        in source
    )


def test_learning_engine_api_empty_history(
    monkeypatch,
):
    monkeypatch.setattr(
        dashboard,
        "load_learning_history",
        lambda: [],
    )

    client = dashboard.app.test_client()

    response = client.get(
        "/api/learning-engine"
    )

    assert response.status_code == 200

    assert response.get_json() == {
        "available": False,
        "evaluation_count": 0,
        "message": (
            "No Learning Engine evaluation "
            "history found."
        ),
    }


def test_learning_engine_api_returns_latest_summary(
    monkeypatch,
):
    older = _record(
        history_id="learning_old",
        recorded_at=(
            "2026-09-27T08:00:00+00:00"
        ),
        result="NO_PROPOSAL",
        proposal_id=None,
        fingerprint="b" * 64,
    )

    latest = _record()

    history = [
        older,
        latest,
    ]

    monkeypatch.setattr(
        dashboard,
        "load_learning_history",
        lambda: deepcopy(history),
    )

    client = dashboard.app.test_client()

    response = client.get(
        "/api/learning-engine"
    )

    assert response.status_code == 200

    data = response.get_json()

    assert set(data) == EXPECTED_TOP_LEVEL_KEYS

    assert data["available"] is True
    assert data["evaluation_count"] == 2

    assert (
        data["history_id"]
        == latest["history_id"]
    )
    assert (
        data["recorded_at"]
        == latest["recorded_at"]
    )
    assert (
        data["champion_version"]
        == "strategy_14"
    )
    assert (
        data["current_parameters"]
        == latest["current_parameters"]
    )
    assert (
        data[
            "selection_dataset_fingerprint"
        ]
        == "a" * 64
    )
    assert (
        data["result"]
        == "PROPOSAL_CREATED"
    )
    assert (
        data["proposal_id"]
        == "proposal_test"
    )


def test_learning_engine_api_exposes_only_evidence_summary(
    monkeypatch,
):
    record = _record()

    monkeypatch.setattr(
        dashboard,
        "load_learning_history",
        lambda: [deepcopy(record)],
    )

    client = dashboard.app.test_client()

    response = client.get(
        "/api/learning-engine"
    )

    assert response.status_code == 200

    data = response.get_json()
    evidence = data["evidence"]

    assert set(evidence) == EXPECTED_EVIDENCE_KEYS

    assert evidence == {
        "version": "proposal_evidence_v1",
        "ready": True,
        "development_rows": 65,
        "champion_rows": 65,
        "usable_outcome_rows": 65,
        "wins": 15,
        "losses": 50,
        "breakevens": 0,
        "invalid_outcome_rows": 0,
        "minimum_champion_development_rows": 25,
        "minimum_usable_outcome_rows": 25,
        "minimum_win_rows": 5,
        "minimum_loss_rows": 5,
        "blocking_reasons": [],
    }

    serialized = response.get_data(
        as_text=True
    )

    assert "features" not in serialized
    assert "labels" not in serialized
    assert "closed_trades" not in serialized
    assert "selection_dataset" not in data
    assert "proposal_evidence" not in data


def test_learning_engine_api_handles_corrupt_history_safely(
    monkeypatch,
):
    def fail_to_load():
        raise (
            dashboard
            .LearningHistoryPersistenceError(
                "corrupt test history"
            )
        )

    monkeypatch.setattr(
        dashboard,
        "load_learning_history",
        fail_to_load,
    )

    client = dashboard.app.test_client()

    response = client.get(
        "/api/learning-engine"
    )

    assert response.status_code == 503

    assert response.get_json() == {
        "available": False,
        "evaluation_count": 0,
        "message": (
            "Learning Engine history "
            "is unavailable."
        ),
    }


def test_dashboard_has_learning_engine_section():
    html = dashboard.DASHBOARD_HTML

    assert "Learning Engine" in html

    required_ids = {
        "learningEvaluationCount",
        "learningResult",
        "learningChampionVersion",
        "learningRecordedAt",
        "learningProposalId",
        "learningEvidenceReady",
        "learningDevelopmentRows",
        "learningUsableOutcomes",
        "learningWins",
        "learningLosses",
        "learningBreakevens",
        "learningBlockingReasons",
        "learningScoreThreshold",
        "learningStopLoss",
        "learningTakeProfit",
        "learningFingerprint",
    }

    for element_id in required_ids:
        assert (
            f'id="{element_id}"'
            in html
        )


def test_dashboard_updates_learning_engine_from_api():
    source = Path(
        "dashboard.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    assert (
        "async function updateLearningEngine()"
        in source
    )
    assert (
        '"/api/learning-engine"'
        in source
    )

    required_ids = {
        "learningEvaluationCount",
        "learningResult",
        "learningChampionVersion",
        "learningRecordedAt",
        "learningProposalId",
        "learningEvidenceReady",
        "learningDevelopmentRows",
        "learningUsableOutcomes",
        "learningWins",
        "learningLosses",
        "learningBreakevens",
        "learningBlockingReasons",
        "learningScoreThreshold",
        "learningStopLoss",
        "learningTakeProfit",
        "learningFingerprint",
    }

    for element_id in required_ids:
        assert (
            f'"{element_id}"'
            in source
        )

    assert "updateLearningEngine();" in source

    assert (
        "setInterval("
        in source
    )
    assert (
        "updateLearningEngine,"
        in source
    )
    assert "60000" in source


def test_dashboard_learning_engine_is_read_only():
    source = Path(
        "dashboard.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    forbidden = {
        "evaluate_and_record_learning",
        "assess_proposal_evidence",
        "build_proposal_selection_dataset",
        "propose_strategy",
        "save_proposal",
        "record_learning_history",
        "recover_learning_history_from_proposal_history",
    }

    for name in forbidden:
        assert name not in source
