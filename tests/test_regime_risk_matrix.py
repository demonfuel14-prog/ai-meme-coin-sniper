from python.regime_risk_matrix import build_regime_risk_matrix


def row(timestamp, price, liquidity):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": price,
        "liquidity_usd": liquidity,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_every_observation_is_accounted_for():
    rows = [
        row("2026-01-01T00:00:00Z", 1.00, 50000),
        row("2026-01-01T00:01:00Z", 1.01, 50000),
        row("2026-01-01T00:02:00Z", 1.02, 1000),
        row("2026-01-01T00:03:00Z", 1.03, 50000),
    ]

    matrix = build_regime_risk_matrix(rows)

    assert sum(item.observations for item in matrix) == len(rows)


def test_matrix_is_deterministic():
    rows = [
        row("2026-01-01T00:00:00Z", 1, 50000),
        row("2026-01-01T00:01:00Z", 1.1, 50000),
    ]

    assert build_regime_risk_matrix(rows) == build_regime_risk_matrix(rows)
