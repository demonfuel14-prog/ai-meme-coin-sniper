from python.phase18_execution_inventory import inventory

def test_existing_execution_interfaces_are_inventory_only():
    report = inventory()
    assert report["simulation_only"] is True
    assert report["files"]["python/execution_simulator.py"]["exists"] is True
    assert report["files"]["python/execution_simulator.py"]["simulate_execution"] is True
    assert report["files"]["python/paper_trading.py"]["exists"] is True