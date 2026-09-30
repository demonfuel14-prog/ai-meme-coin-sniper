from python.phase20_safety_review import validate_epoch_snapshot


def test_epoch_snapshot_requires_simulation_only_and_no_auto_promotion():
    epoch = "production_paper_test_epoch"
    checks = validate_epoch_snapshot({
        "epoch_id": epoch,
        "mode": "simulation_only",
        "automatic_champion_promotion_allowed": False,
    }, epoch)
    assert all(item.passed for item in checks)
    bad = validate_epoch_snapshot({
        "epoch_id": epoch,
        "mode": "live",
        "automatic_champion_promotion_allowed": True,
    }, epoch)
    assert any(not item.passed for item in bad)