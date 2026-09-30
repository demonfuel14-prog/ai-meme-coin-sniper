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


def test_monitor_coordinator_start_poll_and_scan_signals(monkeypatch, tmp_path):
    data = tmp_path / "data"
    _data(data)
    monkeypatch.setattr(monitoring, "load_runtime_state", lambda: {"consecutive_scan_failures": 0})
    monkeypatch.setattr(monitoring, "resource_incident", lambda *args, **kwargs: None)
    transport = FakeTransport()
    monitor = monitoring.Phase16Monitor(
        data_dir=data,
        heartbeat_url="unused",
        scan_interval_seconds=60,
        discord_sender=lambda _: None,
        environ={"RAILWAY_ENVIRONMENT_NAME": "production"},
        transport=transport,
    )
    status = monitor.startup()
    assert status["ready"]
    monitor.scan_started()
    monitor.scan_success()
    assert "log" in transport.signals
    assert "start" in transport.signals
    assert (data / "phase16_monitoring_state.json").is_file()