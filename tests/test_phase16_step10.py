from python.phase16_monitoring import scanner_failure_incident


def test_scanner_failures_escalate_after_three_consecutive_failures():
    identity = {"epoch_id": "e1"}
    assert scanner_failure_incident({"consecutive_scan_failures": 0}, identity) is None
    warning = scanner_failure_incident(
        {"consecutive_scan_failures": 1, "last_scan_error": "one"},
        identity,
    )
    critical = scanner_failure_incident(
        {"consecutive_scan_failures": 3, "last_scan_error": "three"},
        identity,
    )
    assert warning["severity"] == "warning"
    assert critical["severity"] == "critical"
    assert critical["details"]["consecutive_scan_failures"] == 3