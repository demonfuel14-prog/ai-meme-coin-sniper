from pathlib import Path
from python.phase19_acceptance import full_system_acceptance, phase19_contract


def test_phase19_release_acceptance_and_safety_boundary():
    run_bot = Path("run_bot.py").read_text(encoding="utf-8-sig")
    module = Path("python/phase19_acceptance.py").read_text(encoding="utf-8-sig")
    docs = Path("PHASE19_FULL_SYSTEM_ACCEPTANCE.md").read_text(encoding="utf-8-sig")
    contract = phase19_contract()
    report = full_system_acceptance()
    assert report.ready is True and report.checks_failed == 0
    assert '@app.get("/phase19/acceptance")' in run_bot
    assert '@app.get("/phase18/execution")' in run_bot
    assert contract["simulation_only"] is True
    assert contract["real_money_execution_allowed"] is False
    assert contract["live_order_submission_allowed"] is False
    assert contract["wallet_integration_allowed"] is False
    assert contract["automatic_champion_promotion_allowed"] is False
    assert contract["production_state_mutation_allowed"] is False
    lowered = module.lower()
    for term in ("private_key", "seed_phrase", "send_transaction", "sign_transaction"):
        assert term not in lowered
    assert "PHASE18_EXECUTION_INTERFACE.execute(" not in run_bot
    assert "PHASE18_EXECUTION_INTERFACE.submit(" not in run_bot
    assert "Existing production paper epoch is not reset" in docs
    assert "Real-money execution is disabled" in docs