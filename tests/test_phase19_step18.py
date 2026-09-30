from python.phase19_acceptance import full_system_acceptance, phase19_status


def test_full_system_acceptance_report_is_ready_and_deterministic():
    first = full_system_acceptance()
    second = full_system_acceptance()
    assert first.ready is True
    assert first.checks_failed == 0
    assert first.checks_total >= 20
    assert first.fingerprint == second.fingerprint
    status = phase19_status()
    assert status["ready"] is True
    assert status["status"] == "accepted"
    assert "checks" not in status
    assert status["simulation_only"] is True
    assert status["production_state_mutation_allowed"] is False