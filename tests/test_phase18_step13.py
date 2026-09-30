import pytest
from python.phase18_execution_interface import ALLOWED_TRANSITIONS, ExecutionInterfaceSimulator, SimulatedOrderRequest

def test_state_machine_rejects_invalid_terminal_transition():
    assert "EXECUTING" in ALLOWED_TRANSITIONS["ACKNOWLEDGED"]
    engine = ExecutionInterfaceSimulator()
    ack = engine.submit(SimulatedOrderRequest("a", "M", "buy", 1, 10, idempotency_key="state"))
    engine.cancel(ack.order_id)
    with pytest.raises(ValueError): engine._transition(ack.order_id, "EXECUTING")