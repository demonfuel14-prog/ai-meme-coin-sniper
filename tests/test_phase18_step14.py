from types import SimpleNamespace
from python.phase18_execution_interface import ExecutionInterfaceSimulator, SimulatedOrderRequest

def test_execution_reconciliation_matches_receipts():
    def adapter(req, amount):
        return SimpleNamespace(success=True, filled_usd=amount, execution_price=1, token_amount=amount, trading_fee_usd=.1, network_fee_usd=.01, slippage_pct=0, latency_ms=1, partial_fill=False, failure_reason=None, cash_change_usd=-amount-.11)
    engine = ExecutionInterfaceSimulator(adapter=adapter)
    ack = engine.submit(SimulatedOrderRequest("a", "M", "buy", 1, 10, idempotency_key="recon"))
    engine.execute(ack.order_id)
    report = engine.reconcile()
    assert report["consistent"] is True and report["orders"] == 1 and report["receipts"] == 1 and report["fees_usd"] == .11