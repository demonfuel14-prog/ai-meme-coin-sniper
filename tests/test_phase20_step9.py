from python.phase20_safety_review import review_network_boundary


def test_network_boundary_rejects_live_chain_clients_but_allows_monitoring_http():
    safe = review_network_boundary("import requests\n# monitoring only")
    assert all(item.passed for item in safe)
    unsafe = review_network_boundary("from web3 import Web3")
    assert any(not item.passed for item in unsafe)