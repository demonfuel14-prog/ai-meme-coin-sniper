from pathlib import Path


def test_phase15_recovery_and_rollover_protections_remain_wired():
    source = Path("run_bot.py").read_text(encoding="utf-8-sig")
    assert "initialize_production_runtime()" in source
    assert "perform_startup_rollover_if_requested" in source
    assert '@app.get("/phase15/health")' in source