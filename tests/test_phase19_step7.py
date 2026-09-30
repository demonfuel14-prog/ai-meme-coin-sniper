from pathlib import Path


def test_phase16_monitoring_and_incident_protections_are_preserved():
    source = Path("run_bot.py").read_text(encoding="utf-8-sig")
    assert '@app.get("/phase16/monitoring")' in source
    assert "initialize_phase16_monitoring(" in source
    assert "phase16_scan_started(" in source
    assert "phase16_scan_success(" in source
    assert "phase16_scan_failure(" in source