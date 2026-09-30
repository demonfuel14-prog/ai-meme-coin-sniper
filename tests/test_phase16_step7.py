from python.phase16_monitoring import IncidentStore


def test_incident_store_is_persistent_and_history_is_bounded(tmp_path):
    store = IncidentStore(tmp_path / "phase16.json")
    state = store.default_state()
    state["history"] = [{"event": str(i)} for i in range(400)]
    store.save(state)
    loaded = store.load()
    assert len(loaded["history"]) == 250
    assert loaded["history"][0]["event"] == "150"
    assert loaded["history"][-1]["event"] == "399"
    assert not list(tmp_path.glob("*.tmp"))