from python.phase16_monitoring import build_incident, incident_fingerprint


def test_incident_fingerprint_is_stable_and_severity_is_explicit():
    a = incident_fingerprint("scanner_failure", "scheduled_scanner")
    b = incident_fingerprint("scanner_failure", "scheduled_scanner")
    c = incident_fingerprint("scanner_stale", "scheduled_scanner")
    assert a == b
    assert a != c
    incident = build_incident(
        kind="scanner_failure",
        key="scheduled_scanner",
        severity="critical",
        message="failed",
    )
    assert incident["incident_id"] == a
    assert incident["severity"] == "critical"