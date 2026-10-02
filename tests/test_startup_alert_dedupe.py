from python import runtime_monitor


def test_startup_alert_claim_is_once_per_identity(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_monitor, "RUNTIME_STATE_PATH", tmp_path / "runtime_state.json")
    assert runtime_monitor.claim_startup_alert("deployment-a") is True
    assert runtime_monitor.claim_startup_alert("deployment-a") is False
    assert runtime_monitor.claim_startup_alert("deployment-b") is True


def test_failed_startup_alert_claim_can_be_retried(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_monitor, "RUNTIME_STATE_PATH", tmp_path / "runtime_state.json")
    assert runtime_monitor.claim_startup_alert("deployment-a") is True
    runtime_monitor.release_startup_alert_claim("deployment-a")
    assert runtime_monitor.claim_startup_alert("deployment-a") is True
