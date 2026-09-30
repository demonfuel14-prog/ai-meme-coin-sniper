import python.phase17_security as security


def test_phase17_status_is_minimized_and_read_only(monkeypatch):
    monkeypatch.setattr(
        security,
        "_SECURITY_STATUS",
        {
            "ready": True,
            "status": "secure",
            "environment_secure": True,
            "critical_files_secure": True,
            "persistent_secret_scan_secure": True,
            "identity": {
                "deployment_id": "private-detail",
            },
            "environment": {
                "internal": "detail",
            },
        },
    )

    status = security.phase17_status()

    assert status["ready"] is True
    assert status["status"] == "secure"
    assert status["security_headers_enabled"] is True
    assert "identity" not in status
    assert "environment" not in status
    assert status["simulation_only"] is True
    assert status["automatic_champion_promotion_allowed"] is False
    assert status["real_money_execution_allowed"] is False