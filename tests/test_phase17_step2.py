from python.phase17_security_inventory import audit_security_surface


def test_phase17_security_surface_inventory():
    report = audit_security_surface()

    assert report["railway_health"]
    assert report["phase15_health"]
    assert report["phase16_monitoring"]
    assert report["heartbeat_environment_secret"]
    assert report["phase15_preflight"]
    assert report["phase16_monitoring_init"]
    assert report["rollover_context_loader"]
    assert report["graceful_shutdown"]
    assert report["phase16_secret_safe"]
    assert report["simulation_only"] is True
    assert report["automatic_champion_promotion_allowed"] is False
    assert report["real_money_execution_allowed"] is False