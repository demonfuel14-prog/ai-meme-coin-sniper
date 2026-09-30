import json

from python.phase17_security import (
    CRITICAL_STATE_FILES,
    build_security_readiness,
)


def test_security_readiness_combines_environment_files_and_secret_scan(tmp_path):
    data = tmp_path / "data"
    data.mkdir()

    for name in CRITICAL_STATE_FILES:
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

    report = build_security_readiness(
        data,
        environ={
            "RAILWAY_ENVIRONMENT_NAME": "production",
            "RAILWAY_GIT_BRANCH": "main",
            "RAILWAY_GIT_COMMIT_SHA": "abc123",
            "RAILWAY_DEPLOYMENT_ID": "deploy-1",
            "HEARTBEAT_URL": heartbeat,
        },
    )

    assert report["ready"] is True
    assert report["status"] == "secure"
    assert report["environment_secure"] is True
    assert report["critical_files_secure"] is True
    assert report["persistent_secret_scan_secure"] is True
    assert report["simulation_only"] is True
    assert report["real_money_execution_allowed"] is False