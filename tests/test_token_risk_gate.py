from python.token_risk_gate import TokenRiskGate


def row(liquidity):
    return {
        "timestamp": "2026-01-01T00:00:00Z",
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1,
        "liquidity_usd": liquidity,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_safe_entry_allowed():
    assert TokenRiskGate().evaluate(row(50000)).entry_allowed


def test_blocked_entry_rejected():
    assert not TokenRiskGate().evaluate(row(1000)).entry_allowed
