from datetime import datetime, timedelta, timezone

import python.phase16_monitoring as monitoring


def test_stale_scanner_uses_phase15_freshness_model(monkeypatch):
    now = datetime.now(timezone.utc)
    old = (now - timedelta(seconds=700)).isoformat()
    fresh = (now - timedelta(seconds=20)).isoformat()
    stale = monitoring.stale_scanner_incident(
        {"last_scan_success_at": old, "consecutive_scan_failures": 0},
        {"epoch_id": "e1"},
        scan_interval_seconds=60,
    )
    healthy = monitoring.stale_scanner_incident(
        {"last_scan_success_at": fresh, "consecutive_scan_failures": 0},
        {"epoch_id": "e1"},
        scan_interval_seconds=60,
    )
    assert stale is not None
    assert stale["kind"] == "scanner_stale"
    assert stale["severity"] == "critical"
    assert healthy is None