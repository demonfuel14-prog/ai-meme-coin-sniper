from pathlib import Path
from python.phase18_execution_interface import phase18_contract

def test_phase18_release_safety_boundary():
    run_bot = Path("run_bot.py").read_text(encoding="utf-8-sig")
    module = Path("python/phase18_execution_interface.py").read_text(encoding="utf-8-sig")
    docs = Path("PHASE18_EXECUTION_INTERFACE_SIMULATOR.md").read_text(encoding="utf-8-sig")
    contract = phase18_contract()
    assert '@app.get("/phase18/execution")' in run_bot
    assert '@app.get("/phase17/security")' in run_bot
    assert contract["simulation_only"] is True
    assert contract["real_money_execution_allowed"] is False
    assert contract["live_order_submission_allowed"] is False
    assert contract["wallet_integration_allowed"] is False
    assert contract["automatic_champion_promotion_allowed"] is False
    forbidden = ("private_key", "seed_phrase", "send_transaction", "sign_transaction")
    lowered = module.lower()
    for term in forbidden:
        assert term not in lowered
    assert "Existing production paper epoch is not reset" in docs
    assert "Real-money execution is disabled" in docs