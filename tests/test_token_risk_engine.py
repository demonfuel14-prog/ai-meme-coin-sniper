from python.token_risk_engine import TokenRiskEngine


def row(**changes):
    value = {
        "timestamp": "2026-01-01T00:00:00Z",
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1.0,
        "liquidity_usd": 50000,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }
    value.update(changes)
    return value


def test_healthy_observation_passes():
    result = TokenRiskEngine().assess(row())

    assert result.classification == "PASS"
    assert result.allowed is True


def test_low_liquidity_blocks():
    result = TokenRiskEngine().assess(
        row(liquidity_usd=1000)
    )

    assert result.classification == "BLOCK"
    assert result.allowed is False


def test_assessment_is_deterministic():
    engine = TokenRiskEngine()

    assert engine.assess(row()) == engine.assess(row())


def test_missing_onchain_evidence_is_not_fabricated():
    result = TokenRiskEngine().assess(row())

    assert "holder_concentration" in result.unavailable_checks
    assert "honeypot_status" in result.unavailable_checks
