from python.phase18_execution_interface import ExecutionInterfaceSimulator, SimulatedOrderRequest

def test_submit_returns_simulation_only_acknowledgement():
    engine = ExecutionInterfaceSimulator()
    ack = engine.submit(SimulatedOrderRequest("a", "M", "buy", 1, 100, idempotency_key="ack-1"))
    assert ack.state == "ACKNOWLEDGED" and ack.simulation_only is True and ack.duplicate is False