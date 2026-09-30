import json

import python.phase16_monitoring as monitoring


class FakeTransport:
    configured = True

    def __init__(self):
        self.signals = []

    def signal(self, signal, payload=None):
        self.signals.append(signal)
        return {"configured": True, "ok": True, "signal": signal, "attempts": 1, "status_code": 200, "error": None}


def _data(path):
    path.mkdir()
    (path / "paper_trade_history.json").write_text(json.dumps({"starting_balance": 1000.0, "virtual_balance": 1000.0, "open_positions": [], "closed_trades": []}), encoding="utf-8")
    (path / "production_paper_epoch.json").write_text(json.dumps({"epoch_id": "e1", "mode": "simulation_only", "starting_balance_usd": 1000.0, "automatic_champion_promotion_allowed": False, "validation_run_id": "v1"}), encoding="utf-8")
    (path / "production_paper_rollover_state.json").write_text(json.dumps({"status": "COMPLETED", "new_epoch_id": "e1"}), encoding="utf-8")


def test_failure_injection_opens_dedupes_and_recovers_scanner_incident(monkeypatch, tmp_path):
    data = tmp_path / "data"
    _data(data)
    runtime = {"consecutive_scan_failures": 1, "last_scan_error": "boom"}
    monkeypatch.setattr(monitoring, "load_runtime_state", lambda: dict(runtime))
    monkeypatch.setattr(monitoring, "resource_incident", lambda *args, **kwargs: None)
    monkeypatch.setattr(monitoring, "readiness_incident", lambda *args, **kwargs: None)
    monkeypatch.setattr(monitoring, "storage_incident", lambda *args, **kwargs: None)
    monkeypatch.setattr(monitoring, "stale_scanner_incident", lambda *args, **kwargs: None)
    transport = FakeTransport()
    alerts = []
    monitor = monitoring.Phase16Monitor(
        data_dir=data,
        heartbeat_url="unused",
        scan_interval_seconds=60,
        discord_sender=alerts.append,
        environ={},
        transport=transport,
        cooldown_seconds=3600,
    )
    monitor.poll()
    monitor.poll()
    state = monitor.store.load()
    incident_id = monitoring.incident_fingerprint("scanner_failure", "scheduled_scanner")
    assert state["incidents"][incident_id]["status"] == "open"
    assert state["incidents"][incident_id]["occurrences"] == 2
    assert state["incidents"][incident_id]["notification_count"] == 1
    runtime["consecutive_scan_failures"] = 0
    monitor.poll()
    state = monitor.store.load()
    assert state["incidents"][incident_id]["status"] == "resolved"
    assert any("RECOVERED" in item for item in alerts)