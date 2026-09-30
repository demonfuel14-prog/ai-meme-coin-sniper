from types import SimpleNamespace
from python.phase18_execution_interface import ExecutionInterfaceSimulator, SimulatedOrderRequest

def adapter(req, amount):
    return SimpleNamespace(success=True, filled_usd=amount, execution_price=req.market_price, token_amount=amount/req.market_price, trading_fee_usd=0, network_fee_usd=0, slippage_pct=0, latency_ms=1, partial_fill=False, failure_reason=None, cash_change_usd=-amount)

def test_retry_is_idempotent_and_does_not_execute_twice():
    calls = {"n": 0}
    def counted(req, amount):
        calls["n"] += 1
        return adapter(req, amount)
    engine = ExecutionInterfaceSimulator(adapter=counted)
    req = SimulatedOrderRequest("a", "M", "buy", 1, 10, idempotency_key="retry")
    a1, r1 = engine.retry(req)
    a2, r2 = engine.retry(req)
    assert a1.order_id == a2.order_id and a2.duplicate is True and r1 == r2 and calls["n"] == 1