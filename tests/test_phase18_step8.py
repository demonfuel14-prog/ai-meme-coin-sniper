from python.phase18_execution_interface import ExecutionInterfaceSimulator, FaultProfile, SimulatedOrderRequest

def test_forced_rejection_never_calls_real_execution():
    called = {"value": False}
    def adapter(req, amount):
        called["value"] = True
    engine = ExecutionInterfaceSimulator(adapter=adapter)
    ack = engine.submit(SimulatedOrderRequest("a", "M", "sell", 1, 20, idempotency_key="reject"))
    receipt = engine.execute(ack.order_id, FaultProfile(reject_reason="simulated_reject"))
    assert receipt.state == "REJECTED" and receipt.failure_reason == "simulated_reject" and called["value"] is False