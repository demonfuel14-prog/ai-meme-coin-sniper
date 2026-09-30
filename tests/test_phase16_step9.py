from python.phase16_monitoring import IncidentManager, IncidentStore, build_incident


def test_incident_recovery_is_recorded_once(tmp_path):
    store = IncidentStore(tmp_path / "state.json")
    manager = IncidentManager(store)
    incident = build_incident(
        kind="storage_integrity",
        key="production_storage",
        severity="critical",
        message="bad",
    )
    manager.open(incident)
    recovered = manager.resolve(incident["incident_id"])
    again = manager.resolve(incident["incident_id"])
    assert recovered["action"] == "recovered"
    assert recovered["notify"] is True
    assert again["action"] == "noop"
    assert again["notify"] is False
    state = store.load()
    assert state["incidents"][incident["incident_id"]]["status"] == "resolved"
    assert any(item.get("event") == "recovered" for item in state["history"])