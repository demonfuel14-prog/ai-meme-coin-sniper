from pathlib import Path


def test_phase16_monitoring_and_phase17_security_remain_wired():
    source = Path("run_bot.py").read_text(encoding="utf-8-sig")
    assert "initialize_phase16_monitoring(" in source
    assert "initialize_phase17_security()" in source
    assert '@app.get("/phase16/monitoring")' in source
    assert '@app.get("/phase17/security")' in source
    assert "apply_security_headers(response)" in source