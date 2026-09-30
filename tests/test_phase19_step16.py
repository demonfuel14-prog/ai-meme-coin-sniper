from pathlib import Path


def test_public_status_surfaces_and_security_header_wiring_are_preserved():
    source = Path("run_bot.py").read_text(encoding="utf-8-sig")
    for route in (
        '@app.get("/phase15/health")',
        '@app.get("/phase16/monitoring")',
        '@app.get("/phase17/security")',
        '@app.get("/phase18/execution")',
    ):
        assert route in source
    assert "apply_security_headers(response)" in source
    assert "public_phase16_status(" in source