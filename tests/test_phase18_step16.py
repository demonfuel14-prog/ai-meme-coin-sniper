from python.phase18_execution_interface import ExecutionInterfaceSimulator, SimulatedOrderRequest

def test_atomic_state_survives_restart_and_inflight_recovers(tmp_path):
    path = tmp_path / "phase18.json"
    first = ExecutionInterfaceSimulator(state_path=path)
    ack = first.submit(SimulatedOrderRequest("a", "M", "buy", 1, 10, idempotency_key="recover"))
    first._transition(ack.order_id, "EXECUTING")
    second = ExecutionInterfaceSimulator(state_path=path)
    assert second.recover_inflight() == 1
    assert second.state["orders"][ack.order_id]["state"] == "TIMED_OUT"
    third = ExecutionInterfaceSimulator(state_path=path)
    assert third.state["orders"][ack.order_id]["receipt"]["failure_reason"] == "restart_recovery_timeout"