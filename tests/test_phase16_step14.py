import python.phase16_monitoring as monitoring


def test_resource_detector_warns_and_escalates_on_low_disk(monkeypatch, tmp_path):
    identity = {"epoch_id": "e1"}

    monkeypatch.setattr(
        monitoring,
        "collect_runtime_telemetry",
        lambda _: {"volume_total_bytes": 1000, "volume_free_bytes": 90, "max_rss_bytes": 1},
    )
    warning = monitoring.resource_incident(tmp_path, identity, environ={})
    assert warning["severity"] == "warning"

    monkeypatch.setattr(
        monitoring,
        "collect_runtime_telemetry",
        lambda _: {"volume_total_bytes": 1000, "volume_free_bytes": 40, "max_rss_bytes": 1},
    )
    critical = monitoring.resource_incident(tmp_path, identity, environ={})
    assert critical["severity"] == "critical"