import json

from python.phase16_monitoring import build_monitoring_identity, build_monitoring_payload


def test_monitoring_payload_contains_epoch_identity_without_secret_fields(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "production_paper_epoch.json").write_text(
        json.dumps(
            {
                "epoch_id": "epoch-1",
                "validation_run_id": "validation-1",
                "mode": "simulation_only",
                "automatic_champion_promotion_allowed": False,
            }
        ),
        encoding="utf-8",
    )
    env = {
        "RAILWAY_GIT_COMMIT_SHA": "abc123",
        "RAILWAY_GIT_BRANCH": "main",
        "RAILWAY_DEPLOYMENT_ID": "deploy-1",
        "RAILWAY_SERVICE_NAME": "ai-meme-coin-sniper",
        "RAILWAY_ENVIRONMENT_NAME": "production",
        "HEARTBEAT_URL": "https://example.invalid/secret",
    }
    identity = build_monitoring_identity(data, environ=env)
    payload = build_monitoring_payload(
        identity=identity,
        event="test",
        details={"heartbeat_url": env["HEARTBEAT_URL"], "safe": "yes"},
    )
    assert payload["epoch_id"] == "epoch-1"
    assert payload["validation_run_id"] == "validation-1"
    assert payload["git_commit"] == "abc123"
    assert payload["simulation_only"] is True
    assert payload["automatic_champion_promotion_allowed"] is False
    assert payload["real_money_execution_allowed"] is False
    assert "heartbeat_url" not in payload["details"]
    assert "secret" not in json.dumps(payload)