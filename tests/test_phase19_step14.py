from types import SimpleNamespace
from python.phase18_execution_interface import ExecutionInterfaceSimulator, SimulatedOrderRequest


def test_execution_accounting_reconciliation_acceptance():
    def adapter(req, amount):
        return SimpleNamespace(
            success=True, filled_usd=amount, execution_price=req.market_price,
            token_amount=amount / req.market_price, trading_fee_usd=0.10,
            network_fee_usd=0.01, slippage_pct=0.002, latency_ms=20,
            partial_fill=False, failure_reason=None, cash_change_usd=-amount,
        )
    engine = ExecutionInterfaceSimulator(adapter=adapter)
    ack = engine.submit(SimulatedOrderRequest("a", "M", "buy", 2, 100, idempotency_key="recon"))
    receipt = engine.execute(ack.order_id)
    recon = engine.reconcile()
    assert receipt.total_fees_usd == 0.11
    assert recon["orders"] == 1 and recon["terminal_orders"] == 1 and recon["receipts"] == 1
    assert recon["filled_usd"] == 100.0 and recon["fees_usd"] == 0.11
    assert recon["consistent"] is True and recon["simulation_only"] is True