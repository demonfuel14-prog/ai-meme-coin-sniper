from pathlib import Path


def test_phase17_release_wiring_and_security_boundary():
    run_bot = Path(
        "run_bot.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    security = Path(
        "python/phase17_security.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    docs = Path(
        "PHASE17_SECURITY_HARDENING.md"
    ).read_text(
        encoding="utf-8-sig"
    )

    assert '@app.get("/phase17/security")' in run_bot
    assert '@app.get("/phase16/monitoring")' in run_bot
    assert '@app.get("/phase15/health")' in run_bot
    assert "initialize_phase17_security()" in run_bot
    assert "initialize_phase16_monitoring(" in run_bot
    assert "initialize_production_runtime()" in run_bot
    assert "perform_startup_rollover_if_requested" in run_bot
    assert "apply_security_headers(response)" in run_bot
    assert "public_phase16_status(" in run_bot

    assert '"real_money_execution_allowed": True' not in security
    assert '"automatic_champion_promotion_allowed": True' not in security
    assert "eval(" not in security
    assert "exec(" not in security
    assert "shell=True" not in security

    assert "Existing production paper epoch is not reset" in docs
    assert "Real-money execution remains disabled" in docs
    assert "No wallet, private-key" in docs