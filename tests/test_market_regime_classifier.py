from python.market_regime_classifier import MarketRegimeClassifier


def row(timestamp, price):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": price,
        "liquidity_usd": 50000,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_composite_regime_is_deterministic():
    rows = [
        row("2026-01-01T00:00:00Z", 100),
        row("2026-01-01T00:01:00Z", 101),
        row("2026-01-01T00:02:00Z", 102),
        row("2026-01-01T00:03:00Z", 103),
    ]

    classifier = MarketRegimeClassifier()

    first = classifier.classify(rows)
    second = classifier.classify(rows)

    assert first == second
    assert len(first) == 4


def test_early_observations_are_explicitly_insufficient():
    result = MarketRegimeClassifier().classify([
        row("2026-01-01T00:00:00Z", 100),
    ])[0]

    assert result.composite_regime == (
        "INSUFFICIENT|INSUFFICIENT|INSUFFICIENT|INSUFFICIENT"
    )
