from pathlib import Path


def test_phase16_release_wiring_and_safety_contract():
    run_bot = Path("run_bot.py").read_text(encoding="utf-8-sig")
    monitoring = Path("python/phase16_monitoring.py").read_text(encoding="utf-8-sig")
    docs = Path("PHASE16_EXTERNAL_MONITORING.md").read_text(encoding="utf-8-sig")

    assert '@app.get("/phase16/monitoring")' in run_bot
    assert '@app.get("/phase15/health")' in run_bot
    assert "initialize_phase16_monitoring(" in run_bot
    assert "phase16_startup_failure(" in run_bot
    assert "perform_startup_rollover_if_requested" in run_bot
    assert "send_heartbeat()" in run_bot

    assert 'real_money_execution_allowed": True' not in monitoring
    assert 'automatic_champion_promotion_allowed": True' not in monitoring
    assert 'automatic_promotion_allowed": True' not in monitoring
    assert "HEARTBEAT_URL" not in monitoring

    assert "Existing production paper epoch is not reset" in docs
    assert "Real-money execution remains disabled" in docs