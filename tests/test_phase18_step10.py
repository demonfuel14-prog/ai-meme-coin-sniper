import pytest
from python.phase18_execution_interface import ExecutionInterfaceSimulator, SimulatedOrderRequest

def test_cancelled_order_cannot_execute():
    engine = ExecutionInterfaceSimulator()
    ack = engine.submit(SimulatedOrderRequest("a", "M", "buy", 1, 10, idempotency_key="cancel"))
    cancelled = engine.cancel(ack.order_id)
    assert cancelled.state == "CANCELLED"
    with pytest.raises(ValueError): engine.execute(ack.order_id)