from types import SimpleNamespace
from python.phase18_execution_interface import ExecutionInterfaceSimulator, SimulatedOrderRequest, phase18_contract

def test_adapter_conformance_and_readiness_model():
    calls = []
    def adapter(req, amount):
        calls.append((req.side, amount))
        return SimpleNamespace(success=True, filled_usd=amount, execution_price=req.market_price, token_amount=amount/req.market_price, trading_fee_usd=0, network_fee_usd=0, slippage_pct=0, latency_ms=0, partial_fill=False, failure_reason=None, cash_change_usd=-amount)
    engine = ExecutionInterfaceSimulator(adapter=adapter)
    ack = engine.submit(SimulatedOrderRequest("a", "M", "sell", 2, 20, idempotency_key="conformance"))
    receipt = engine.execute(ack.order_id)
    status = engine.status()
    assert receipt.state == "FILLED" and calls == [("sell", 20.0)]
    assert status["ready"] is True and status["simulation_only"] is True
    assert status["real_money_execution_allowed"] is False
    assert phase18_contract()["wallet_integration_allowed"] is False