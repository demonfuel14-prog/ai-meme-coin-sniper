from python.phase18_execution_interface import ExecutionInterfaceSimulator, FaultProfile, SimulatedOrderRequest

def test_forced_timeout_is_terminal_and_zero_fill():
    engine = ExecutionInterfaceSimulator(adapter=lambda *_: None)
    ack = engine.submit(SimulatedOrderRequest("a", "M", "buy", 1, 25, idempotency_key="timeout"))
    receipt = engine.execute(ack.order_id, FaultProfile(timeout=True, added_latency_ms=9000))
    assert receipt.state == "TIMED_OUT" and receipt.filled_usd == 0 and receipt.latency_ms == 9000