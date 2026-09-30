from pathlib import Path
from python.phase18_execution_interface import phase18_contract
from python.phase19_acceptance import phase19_contract


def test_cross_phase_safety_invariants_remain_closed():
    p18 = phase18_contract()
    p19 = phase19_contract()
    for contract in (p18, p19):
        assert contract["simulation_only"] is True
        assert contract["real_money_execution_allowed"] is False
        assert contract["live_order_submission_allowed"] is False
        assert contract["wallet_integration_allowed"] is False
        assert contract["automatic_champion_promotion_allowed"] is False
    source = Path("run_bot.py").read_text(encoding="utf-8-sig")
    assert "PHASE18_EXECUTION_INTERFACE.submit(" not in source
    assert "PHASE18_EXECUTION_INTERFACE.execute(" not in source