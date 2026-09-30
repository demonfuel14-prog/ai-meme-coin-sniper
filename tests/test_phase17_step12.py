from python.phase17_security import public_phase16_status


def test_public_phase16_status_removes_internal_incident_details():
    source = {
        "ready": True,
        "status": "healthy",
        "external_monitoring_configured": True,
        "open_incident_count": 1,
        "critical_incident_count": 0,
        "warning_incident_count": 1,
        "open_incidents": [
            {
                "message": "internal detail",
                "details": {"path": "/data/private"},
            }
        ],
        "identity": {
            "deployment_id": "internal-deployment",
        },
        "last_external_signal": {
            "error": "internal",
        },
    }

    public = public_phase16_status(
        source
    )

    assert public["ready"] is True
    assert public["open_incident_count"] == 1
    assert "open_incidents" not in public
    assert "identity" not in public
    assert "last_external_signal" not in public
    assert public["simulation_only"] is True
    assert public["real_money_execution_allowed"] is False