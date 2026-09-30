import json

import python.phase16_monitoring as monitoring


class FakeTransport:
    configured = True

    def signal(self, signal, payload=None):
        return {"configured": True, "ok": True, "signal": signal, "attempts": 1, "status_code": 200, "error": None}


def test_monitoring_status_exposes_safety_and_incident_counts(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "production_paper_epoch.json").write_text(json.dumps({"epoch_id": "e1", "mode": "simulation_only", "automatic_champion_promotion_allowed": False}), encoding="utf-8")
    monitor = monitoring.Phase16Monitor(
        data_dir=data,
        heartbeat_url="unused",
        scan_interval_seconds=60,
        environ={},
        transport=FakeTransport(),
    )
    status = monitor.status()
    assert status["ready"]
    assert status["external_monitoring_configured"]
    assert status["open_incident_count"] == 0
    assert status["simulation_only"] is True
    assert status["automatic_champion_promotion_allowed"] is False
    assert status["real_money_execution_allowed"] is False
    assert "heartbeat_url" not in json.dumps(status).lower()