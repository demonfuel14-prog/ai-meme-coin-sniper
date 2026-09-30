from pathlib import Path


def test_phase17_security_module_avoids_dynamic_execution_and_live_execution():
    source = Path(
        "python/phase17_security.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    forbidden = (
        "eval(",
        "exec(",
        "shell=True",
        "private_key =",
        "seed_phrase =",
        '"real_money_execution_allowed": True',
        '"automatic_champion_promotion_allowed": True',
    )

    for item in forbidden:
        assert item not in source

    assert "HEARTBEAT_URL" in source
    assert "secret_values" in source
    assert "scan_persistent_secret_exposure" in source