from python.phase16_monitoring import (
    ALLOWED_SEVERITIES,
    ALLOWED_SIGNALS,
    DEFAULT_NOTIFICATION_COOLDOWN_SECONDS,
    PHASE16_MONITORING_VERSION,
    build_incident,
)


def test_phase16_contract_is_simulation_safe():
    assert PHASE16_MONITORING_VERSION == "phase16_monitoring_v1"
    assert ALLOWED_SEVERITIES == {"info", "warning", "critical"}
    assert ALLOWED_SIGNALS == {"start", "success", "fail", "log"}
    assert DEFAULT_NOTIFICATION_COOLDOWN_SECONDS >= 60
    incident = build_incident(
        kind="test",
        key="one",
        severity="warning",
        message="test",
        identity={"simulation_only": True},
    )
    assert incident["severity"] == "warning"
    assert len(incident["incident_id"]) == 24