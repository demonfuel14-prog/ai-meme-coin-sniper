from pathlib import Path


def test_phase17_security_and_public_surface_protections_are_preserved():
    source = Path("run_bot.py").read_text(encoding="utf-8-sig")
    security = Path("python/phase17_security.py").read_text(encoding="utf-8-sig")
    assert '@app.get("/phase17/security")' in source
    assert "initialize_phase17_security()" in source
    assert "apply_security_headers(response)" in source
    assert "public_phase16_status(" in source
    assert '"real_money_execution_allowed": True' not in security
    assert '"automatic_champion_promotion_allowed": True' not in security