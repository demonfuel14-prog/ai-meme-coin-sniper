from python.phase20_safety_review import SafetyCheck, build_report, phase20_contract


def test_phase20_contract_is_strictly_paper_only():
    contract = phase20_contract()
    assert contract["baseline_tag"] == "phase19-complete"
    assert contract["simulation_only"] is True
    assert contract["wallet_integration_allowed"] is False
    assert contract["transaction_signing_allowed"] is False
    assert contract["funding_allowed"] is False
    assert contract["exchange_credentials_allowed"] is False
    assert contract["live_order_submission_allowed"] is False
    assert contract["real_money_execution_allowed"] is False
    assert contract["automatic_champion_promotion_allowed"] is False
    assert contract["production_state_mutation_allowed"] is False
    assert contract["live_transition_authorized"] is False
    report = build_report((SafetyCheck("one", True), SafetyCheck("two", True)))
    assert report.ready is True and report.status == "paper_only_accepted"