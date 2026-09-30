from python.phase20_safety_review import SafetyCheck, evidence_fingerprint


def test_safety_evidence_fingerprint_is_deterministic():
    checks = (SafetyCheck("one", True), SafetyCheck("two", False, "blocked"))
    first = evidence_fingerprint(checks)
    second = evidence_fingerprint(checks)
    assert first == second
    assert len(first) == 64