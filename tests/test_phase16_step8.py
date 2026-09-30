from datetime import datetime, timedelta, timezone

from python.phase16_monitoring import IncidentManager, IncidentStore, build_incident


def test_incident_deduplication_and_cooldown(tmp_path):
    store = IncidentStore(tmp_path / "state.json")
    manager = IncidentManager(store, cooldown_seconds=300)
    incident = build_incident(
        kind="scanner_failure",
        key="scheduled_scanner",
        severity="warning",
        message="failure",
    )
    t0 = datetime(2026, 9, 30, tzinfo=timezone.utc)
    first = manager.open(incident, now=t0)
    second = manager.open(incident, now=t0 + timedelta(seconds=60))
    third = manager.open(incident, now=t0 + timedelta(seconds=301))
    assert first["action"] == "opened" and first["notify"]
    assert second["action"] == "ongoing" and not second["notify"]
    assert third["action"] == "renotify" and third["notify"]
    state = store.load()
    record = state["incidents"][incident["incident_id"]]
    assert record["occurrences"] == 3
    assert record["notification_count"] == 2