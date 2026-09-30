from python.phase18_execution_interface import SimulatedOrderRequest, deterministic_order_id, request_fingerprint

def test_order_identity_is_deterministic():
    a = SimulatedOrderRequest("addr", "M", "buy", 1, 100, 50000, 7, idempotency_key="same")
    b = SimulatedOrderRequest("addr", "M", "BUY", 1.0, 100.0, 50000.0, 7, idempotency_key="same")
    assert deterministic_order_id(a) == deterministic_order_id(b)
    assert request_fingerprint(a) == request_fingerprint(b)