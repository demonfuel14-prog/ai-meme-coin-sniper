import json
from python.phase18_execution_interface import ExecutionInterfaceSimulator, SimulatedOrderRequest


def test_isolated_restart_recovery_acceptance(tmp_path):
    state = tmp_path / "phase18_state.json"
    engine = ExecutionInterfaceSimulator(state_path=state)
    ack = engine.submit(SimulatedOrderRequest("a", "M", "buy", 1, 10, idempotency_key="recover"))
    payload = json.loads(state.read_text(encoding="utf-8"))
    payload["orders"][ack.order_id]["state"] = "EXECUTING"
    state.write_text(json.dumps(payload), encoding="utf-8")
    recovered = ExecutionInterfaceSimulator(state_path=state)
    assert recovered.recover_inflight() == 1
    assert recovered.state["orders"][ack.order_id]["state"] == "TIMED_OUT"
    assert recovered.state["orders"][ack.order_id]["receipt"]["failure_reason"] == "restart_recovery_timeout"