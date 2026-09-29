from python.experiment_dashboard import (
    EXPERIMENT_DASHBOARD_VERSION,
    build_experiment_dashboard_snapshot,
)


def _summary():
    return {
        "total_experiments": 3,
        "accepted": 1,
        "rejected": 2,
        "acceptance_rate": 33.333,
        "latest_test_id": "test_003",
        "latest_decision": "REJECTED",
        "latest_decided_at": (
            "2026-09-29T03:00:00+00:00"
        ),
    }


def test_empty_snapshot_is_safe():
    snapshot = (
        build_experiment_dashboard_snapshot(
            state=None,
            history_summary=None,
            latest_result=None,
        )
    )

    assert (
        snapshot[
            "dashboard_version"
        ]
        == EXPERIMENT_DASHBOARD_VERSION
    )

    assert (
        snapshot["available"]
        is False
    )

    assert (
        snapshot["active"]
        is False
    )

    assert (
        snapshot["observations"]
        == 0
    )

    assert (
        snapshot[
            "evidence_blockers"
        ]
        == []
    )


def test_active_testing_snapshot_reports_progress():
    snapshot = (
        build_experiment_dashboard_snapshot(
            state={
                "test_id": (
                    "test_active"
                ),
                "proposal_id": (
                    "proposal_active"
                ),
                "status": "TESTING",
                "champion_version": (
                    "strategy_14"
                ),
                "challenger_version": (
                    "strategy_14_candidate"
                ),
                "observations": 40,
                "minimum_observations": 100,
                "observation_sample_frozen": False,
                "automatic_promotion_allowed": False,
            },
            history_summary=_summary(),
            latest_result=None,
        )
    )

    assert (
        snapshot["available"]
        is True
    )

    assert (
        snapshot["active"]
        is True
    )

    assert (
        snapshot["status"]
        == "TESTING"
    )

    assert (
        snapshot["observations"]
        == 40
    )

    assert (
        snapshot[
            "minimum_observations"
        ]
        == 100
    )

    assert (
        snapshot[
            "observation_progress_pct"
        ]
        == 40.0
    )


def test_evidence_blockers_are_exposed():
    snapshot = (
        build_experiment_dashboard_snapshot(
            state={
                "status": "DRAINING",
                "observations": 100,
                "minimum_observations": 100,
                "observation_sample_frozen": True,
                "drain_complete": True,
                "evidence_requirements": {
                    "ready": False,
                    "champion_closed_trades": 9,
                    "challenger_closed_trades": 10,
                    "minimum_closed_trades_per_arm": 10,
                    "statistical_interval_available": True,
                    "blocking_reasons": [
                        (
                            "insufficient_champion_"
                            "closed_trades"
                        )
                    ],
                },
            },
            history_summary=_summary(),
            latest_result=None,
        )
    )

    assert (
        snapshot[
            "evidence_ready"
        ]
        is False
    )

    assert (
        snapshot[
            "champion_closed_trades"
        ]
        == 9
    )

    assert (
        snapshot[
            "challenger_closed_trades"
        ]
        == 10
    )

    assert (
        snapshot[
            "evidence_blockers"
        ]
        == [
            (
                "insufficient_champion_"
                "closed_trades"
            )
        ]
    )


def test_accepted_result_shows_manual_promotion_only():
    snapshot = (
        build_experiment_dashboard_snapshot(
            state=None,
            history_summary=_summary(),
            latest_result={
                "test_id": (
                    "test_accepted"
                ),
                "status": "DECIDED",
                "decision": "ACCEPTED",
                "promotion_status": (
                    "PENDING_MANUAL_PROMOTION"
                ),
                "automatic_promotion_allowed": False,
                "decision_engine": {
                    "decision_ready": True,
                    "reasons": [
                        (
                            "comparison_rule_passed"
                        )
                    ],
                },
            },
        )
    )

    assert (
        snapshot["active"]
        is False
    )

    assert (
        snapshot["decision"]
        == "ACCEPTED"
    )

    assert (
        snapshot[
            "decision_ready"
        ]
        is True
    )

    assert (
        snapshot[
            "manual_promotion_pending"
        ]
        is True
    )

    assert (
        snapshot[
            "automatic_promotion_allowed"
        ]
        is False
    )


def test_rejected_result_exposes_rejection_reason():
    snapshot = (
        build_experiment_dashboard_snapshot(
            state=None,
            history_summary=_summary(),
            latest_result={
                "status": "DECIDED",
                "decision": "REJECTED",
                "promotion_status": (
                    "NOT_APPLICABLE"
                ),
                "rejection_rules": {
                    "automatic_rejection": True,
                    "rejection_reasons": [
                        (
                            "risk_return_regression"
                        )
                    ],
                },
            },
        )
    )

    assert (
        snapshot["decision"]
        == "REJECTED"
    )

    assert (
        snapshot[
            "automatic_rejection"
        ]
        is True
    )

    assert (
        snapshot[
            "rejection_reasons"
        ]
        == [
            "risk_return_regression"
        ]
    )

    assert (
        snapshot[
            "manual_promotion_pending"
        ]
        is False
    )


def test_dashboard_snapshot_keeps_safety_disabled():
    snapshot = (
        build_experiment_dashboard_snapshot(
            state=None,
            history_summary=_summary(),
            latest_result={
                "status": "DECIDED",
            },
        )
    )

    assert (
        snapshot[
            "automatic_promotion_allowed"
        ]
        is False
    )

    assert (
        snapshot[
            "experiment_can_mutate_champion"
        ]
        is False
    )

    assert (
        snapshot[
            "real_money_execution_allowed"
        ]
        is False
    )


def test_phase4_dashboard_api(
    monkeypatch,
):
    import dashboard as dashboard_module

    monkeypatch.setattr(
        dashboard_module,
        "load_challenger_test_state",
        lambda: {
            "test_id": "api_test",
            "status": "TESTING",
            "observations": 25,
            "minimum_observations": 100,
        },
    )

    monkeypatch.setattr(
        dashboard_module,
        "load_experiment_history",
        lambda: [],
    )

    monkeypatch.setattr(
        dashboard_module,
        "summarize_experiment_history",
        lambda: {
            "total_experiments": 0,
            "accepted": 0,
            "rejected": 0,
            "acceptance_rate": 0.0,
        },
    )

    client = (
        dashboard_module
        .app
        .test_client()
    )

    response = client.get(
        "/api/phase4-experiment"
    )

    assert (
        response.status_code
        == 200
    )

    payload = (
        response.get_json()
    )

    assert (
        payload["available"]
        is True
    )

    assert (
        payload["status"]
        == "TESTING"
    )

    assert (
        payload["test_id"]
        == "api_test"
    )

    assert (
        payload[
            "observation_progress_pct"
        ]
        == 25.0
    )

    assert (
        payload[
            "automatic_promotion_allowed"
        ]
        is False
    )


def test_dashboard_html_contains_phase4_panel():
    import dashboard as dashboard_module

    client = (
        dashboard_module
        .app
        .test_client()
    )

    response = client.get("/")

    assert (
        response.status_code
        == 200
    )

    assert (
        b"phase4ExperimentPanel"
        in response.data
    )

    assert (
        b"/api/phase4-experiment"
        in response.data
    )
