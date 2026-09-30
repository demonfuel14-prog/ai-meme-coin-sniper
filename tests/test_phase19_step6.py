from pathlib import Path
from python.phase19_acceptance import build_report, validate_runtime_source


def test_phase15_runtime_health_and_recovery_are_preserved():
    source = Path("run_bot.py").read_text(encoding="utf-8-sig")
    assert '@app.get("/phase15/health")' in source
    assert "initialize_production_runtime()" in source
    assert "perform_startup_rollover_if_requested" in source
    report = build_report(validate_runtime_source(source))
    assert report.ready is True