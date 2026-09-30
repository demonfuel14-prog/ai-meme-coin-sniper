from python.phase19_acceptance import AcceptanceCheck, build_report, phase19_contract


def test_phase19_contract_and_report_engine_are_strictly_safe():
    contract = phase19_contract()
    assert contract["baseline_tag"] == "phase18-complete"
    assert contract["simulation_only"] is True
    assert contract["real_money_execution_allowed"] is False
    assert contract["live_order_submission_allowed"] is False
    assert contract["wallet_integration_allowed"] is False
    assert contract["automatic_champion_promotion_allowed"] is False
    assert contract["production_state_mutation_allowed"] is False
    report = build_report((AcceptanceCheck("a", True), AcceptanceCheck("b", True)))
    assert report.ready is True and report.checks_failed == 0