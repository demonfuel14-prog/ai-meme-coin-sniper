from types import SimpleNamespace
from python.phase18_execution_interface import ExecutionInterfaceSimulator, SimulatedOrderRequest

def test_receipt_preserves_simulated_fees_slippage_and_latency():
    def adapter(req, amount):
        return SimpleNamespace(success=True, filled_usd=amount, execution_price=1.02, token_amount=98.0, trading_fee_usd=.30, network_fee_usd=.01, slippage_pct=.02, latency_ms=125, partial_fill=False, failure_reason=None, cash_change_usd=-100.31)
    engine = ExecutionInterfaceSimulator(adapter=adapter)
    ack = engine.submit(SimulatedOrderRequest("a", "M", "buy", 1, 100, idempotency_key="costs"))
    receipt = engine.execute(ack.order_id)
    assert receipt.total_fees_usd == .31 and receipt.slippage_pct == .02 and receipt.latency_ms == 125