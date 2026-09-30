from python.phase19_acceptance_inventory import inventory


def test_cross_phase_acceptance_inventory_is_complete():
    report = inventory()
    assert report["simulation_only"] is True
    for name, item in report["files"].items():
        assert item["exists"] is True, name
    run_bot = report["files"]["run_bot.py"]
    assert run_bot["phase15_health"] is True
    assert run_bot["phase16_monitoring"] is True
    assert run_bot["phase17_security"] is True
    assert run_bot["phase18_execution"] is True