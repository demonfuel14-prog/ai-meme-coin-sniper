from python.phase19_acceptance import build_report, validate_epoch_snapshot


def test_production_paper_epoch_snapshot_acceptance_is_read_only():
    checks = validate_epoch_snapshot(
        {"status": "COMPLETED", "new_epoch_id": "epoch", "archive_dir": "/data/archive"},
        {"epoch_id": "epoch", "mode": "simulation_only", "automatic_champion_promotion_allowed": False},
        {"starting_balance": 1000.0, "virtual_balance": 812.5},
        "epoch",
    )
    report = build_report(checks)
    assert report.ready is True
    assert report.checks_total == 7