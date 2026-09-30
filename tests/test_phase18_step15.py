import pytest
from python.phase18_execution_interface import ExecutionInterfaceSimulator, SimulatedOrderRequest

def test_duplicate_key_conflict_is_rejected_without_mutation():
    engine = ExecutionInterfaceSimulator()
    first = SimulatedOrderRequest("a", "M", "buy", 1, 10, idempotency_key="dup")
    second = SimulatedOrderRequest("a", "M", "buy", 1, 11, idempotency_key="dup")
    engine.submit(first)
    before = len(engine.state["orders"])
    with pytest.raises(ValueError): engine.submit(second)
    assert len(engine.state["orders"]) == before