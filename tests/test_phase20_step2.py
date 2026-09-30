from python.phase20_safety_inventory import inventory


def test_phase20_inventory_covers_frozen_stack_and_runtime_isolation():
    report = inventory()
    assert report["simulation_only"] is True
    for name, item in report["files"].items():
        assert item["exists"] is True, name
    runtime = report["files"]["run_bot.py"]
    assert runtime["phase15_health"] is True
    assert runtime["phase16_monitoring"] is True
    assert runtime["phase17_security"] is True
    assert runtime["phase18_execution"] is True
    assert runtime["phase19_acceptance"] is True
    assert runtime["phase18_submit_from_runtime"] is False
    assert runtime["phase18_execute_from_runtime"] is False