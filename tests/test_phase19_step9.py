from python.phase18_execution_interface import phase18_contract


def test_phase18_execution_contract_remains_simulation_only():
    contract = phase18_contract()
    assert contract["simulation_only"] is True
    assert contract["real_money_execution_allowed"] is False
    assert contract["live_order_submission_allowed"] is False
    assert contract["wallet_integration_allowed"] is False
    assert contract["automatic_champion_promotion_allowed"] is False