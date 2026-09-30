import json

from python.phase16_monitoring import readiness_incident, storage_incident


def _healthy_data(path):
    path.mkdir()
    (path / "paper_trade_history.json").write_text(
        json.dumps({"starting_balance": 1000.0, "virtual_balance": 1000.0, "open_positions": [], "closed_trades": []}),
        encoding="utf-8",
    )
    (path / "production_paper_epoch.json").write_text(
        json.dumps({"epoch_id": "e1", "mode": "simulation_only", "starting_balance_usd": 1000.0, "automatic_champion_promotion_allowed": False, "validation_run_id": "v1"}),
        encoding="utf-8",
    )
    (path / "production_paper_rollover_state.json").write_text(
        json.dumps({"status": "COMPLETED", "new_epoch_id": "e1"}),
        encoding="utf-8",
    )


def test_storage_and_readiness_fail_closed_without_mutating_state(tmp_path):
    data = tmp_path / "data"
    _healthy_data(data)
    identity = {"epoch_id": "e1"}
    before = (data / "paper_trade_history.json").read_bytes()
    assert storage_incident(data, identity) is None
    assert readiness_incident(
        data,
        {"consecutive_scan_failures": 0},
        identity,
        scan_interval_seconds=60,
    ) is None
    (data / "production_paper_epoch.json").write_text("{bad", encoding="utf-8")
    incident = storage_incident(data, identity)
    assert incident is not None
    assert incident["severity"] == "critical"
    assert (data / "paper_trade_history.json").read_bytes() == before