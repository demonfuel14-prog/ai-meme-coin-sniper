from python.phase19_acceptance import AcceptanceCheck, acceptance_fingerprint, phase19_contract


def test_acceptance_identity_is_deterministic_and_bound_to_phase18():
    contract = phase19_contract()
    assert contract["baseline_tag"] == "phase18-complete"
    checks = (AcceptanceCheck("one", True), AcceptanceCheck("two", False))
    assert acceptance_fingerprint(checks) == acceptance_fingerprint(checks)
    assert len(acceptance_fingerprint(checks)) == 64