from python.phase16_monitoring_inventory import audit_run_bot


def test_phase16_existing_monitoring_interfaces_are_present():
    audit = audit_run_bot()
    assert audit["heartbeat_url_env"]
    assert audit["heartbeat_sender"]
    assert audit["heartbeat_after_success"]
    assert audit["runtime_state_monitor"]
    assert audit["phase15_health_endpoint"]
    assert audit["railway_health_endpoint"]
    assert audit["discord_sender"]
    assert audit["production_preflight"]
    assert audit["simulation_only_banner"]