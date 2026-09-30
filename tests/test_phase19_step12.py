import pytest
from python.phase18_execution_interface import ExecutionInterfaceSimulator, SimulatedOrderRequest


def test_retry_duplicate_and_conflict_behavior_is_accepted():
    engine = ExecutionInterfaceSimulator()
    first = SimulatedOrderRequest("a", "M", "buy", 1, 10, idempotency_key="same-key")
    ack1 = engine.submit(first)
    ack2 = engine.submit(first)
    assert ack1.order_id == ack2.order_id and ack2.duplicate is True
    conflict = SimulatedOrderRequest("b", "M", "buy", 1, 10, idempotency_key="same-key")
    with pytest.raises(ValueError, match="conflicts"):
        engine.submit(conflict)