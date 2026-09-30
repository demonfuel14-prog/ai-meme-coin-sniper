import json

from python.phase16_monitoring import restart_incident


def test_restart_detector_distinguishes_graceful_and_ungraceful(tmp_path):
    previous = {"deployment_id": "old", "epoch_id": "e1"}
    current = {"deployment_id": "new", "epoch_id": "e1"}
    incident = restart_incident(
        previous_identity=previous,
        current_identity=current,
        data_dir=tmp_path,
    )
    assert incident is not None
    assert incident["kind"] == "runtime_restart"

    (tmp_path / "production_shutdown_checkpoint.json").write_text(
        json.dumps({"identity": {"deployment_id": "old"}, "reason": "SIGTERM"}),
        encoding="utf-8",
    )
    graceful = restart_incident(
        previous_identity=previous,
        current_identity=current,
        data_dir=tmp_path,
    )
    assert graceful is None