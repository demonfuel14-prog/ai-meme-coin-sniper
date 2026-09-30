from types import SimpleNamespace
from python.phase18_execution_interface import ExecutionInterfaceSimulator, FaultProfile, SimulatedOrderRequest

def test_fault_injection_is_explicit_and_deterministic():
    def adapter(req, amount):
        return SimpleNamespace(success=True, filled_usd=amount, execution_price=1, token_amount=amount, trading_fee_usd=0, network_fee_usd=0, slippage_pct=0, latency_ms=10, partial_fill=False, failure_reason=None, cash_change_usd=-amount)
    engine = ExecutionInterfaceSimulator(adapter=adapter)
    ack = engine.submit(SimulatedOrderRequest("a", "M", "buy", 1, 10, idempotency_key="latency"))
    receipt = engine.execute(ack.order_id, FaultProfile(fill_ratio=.5, added_latency_ms=250))
    assert receipt.state == "PARTIALLY_FILLED" and receipt.filled_usd == 5 and receipt.latency_ms == 260