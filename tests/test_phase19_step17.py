from python.phase19_acceptance import AcceptanceCheck, build_report


def test_failed_check_forces_degraded_acceptance_without_side_effects():
    report = build_report((AcceptanceCheck("good", True), AcceptanceCheck("bad", False, "injected")))
    public = report.public()
    assert report.ready is False and report.checks_failed == 1
    assert public["status"] == "degraded"
    assert public["production_state_mutation_allowed"] is False
    assert public["real_money_execution_allowed"] is False