import json

import python.phase17_security as security


def test_phase17_production_startup_preflight(monkeypatch, tmp_path):
    data = tmp_path / "data"
    data.mkdir()

    for name in security.CRITICAL_STATE_FILES:
        payload = {}

        if name == "production_paper_epoch.json":
            payload = {
                "epoch_id": "epoch-1",
                "validation_run_id": "validation-1",
                "mode": "simulation_only",
                "automatic_champion_promotion_allowed": False,
            }

        (data / name).write_text(
            json.dumps(payload),
            encoding="utf-8",
        )

    heartbeat = (
        "https"
        + "://monitor.invalid/"
        + "secret-value-123456789"
    )

    monkeypatch.setattr(
        security,
        "DATA_DIR",
        data,
    )

    monkeypatch.setattr(
        security,
        "_SECURITY_STATUS",
        None,
    )

    report = security.initialize_phase17_security(
        environ={
            "RAILWAY_ENVIRONMENT_NAME": "production",
            "RAILWAY_GIT_BRANCH": "main",
            "RAILWAY_GIT_COMMIT_SHA": "abc123",
            "RAILWAY_DEPLOYMENT_ID": "deploy-1",
            "HEARTBEAT_URL": heartbeat,
        }
    )

    assert report["ready"] is True
    assert (data / security.PHASE17_STATE_FILENAME).is_file()

    persisted = (
        data / security.PHASE17_STATE_FILENAME
    ).read_text(encoding="utf-8")

    assert heartbeat not in persisted