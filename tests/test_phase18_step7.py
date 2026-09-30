from types import SimpleNamespace
from python.phase18_execution_interface import ExecutionInterfaceSimulator, FaultProfile, SimulatedOrderRequest

def adapter(req, amount):
    return SimpleNamespace(success=True, filled_usd=amount, execution_price=req.market_price, token_amount=amount/req.market_price, trading_fee_usd=amount*.001, network_fee_usd=.01, slippage_pct=.002, latency_ms=20, partial_fill=False, failure_reason=None, cash_change_usd=-amount)

def test_forced_partial_fill_is_deterministic():
    engine = ExecutionInterfaceSimulator(adapter=adapter)
    ack = engine.submit(SimulatedOrderRequest("a", "M", "buy", 2, 100, idempotency_key="partial"))
    receipt = engine.execute(ack.order_id, FaultProfile(fill_ratio=.4))
    assert receipt.state == "PARTIALLY_FILLED" and receipt.filled_usd == 40.0 and receipt.partial_fill is True