import pytest
from python.phase18_execution_interface import SimulatedOrderRequest

def test_order_request_normalizes_and_rejects_invalid_values():
    req = SimulatedOrderRequest(" addr ", " MEME ", "BUY", 2.5, 100, 50000).normalized()
    assert req.token_address == "addr" and req.symbol == "MEME" and req.side == "buy"
    with pytest.raises(ValueError): SimulatedOrderRequest("a", "M", "hold", 1, 1).normalized()
    with pytest.raises(ValueError): SimulatedOrderRequest("a", "M", "buy", 0, 1).normalized()