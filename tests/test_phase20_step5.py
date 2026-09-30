from python.phase20_safety_review import scan_runtime_source


def test_runtime_source_scan_detects_live_execution_patterns():
    safe = scan_runtime_source('/phase15/health /phase16/monitoring /phase17/security /phase18/execution /phase19/acceptance')
    assert all(item.passed for item in safe)
    unsafe = scan_runtime_source('from solana.rpc.api import Client\nsend_transaction(tx)')
    assert any(not item.passed for item in unsafe)