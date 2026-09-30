from python.market_regime_config import MarketRegimeConfig
from python.regime_features import RollingRegimeFeatureCalculator


def row(timestamp, price, liquidity=50000, volume=60000):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": price,
        "liquidity_usd": liquidity,
        "volume_24h_usd": volume,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_first_observation_has_no_historical_features():
    result = RollingRegimeFeatureCalculator().calculate([
        row("2026-01-01T00:00:00Z", 100),
    ])[0]

    assert result.history_count == 0
    assert result.avg_liquidity_usd is None
    assert result.source_last_timestamp is None


def test_current_observation_is_not_used_in_its_features():
    result = RollingRegimeFeatureCalculator().calculate([
        row("2026-01-01T00:00:00Z", 100, 10000),
        row("2026-01-01T00:01:00Z", 101, 999999999),
    ])

    assert result[1].avg_liquidity_usd == 10000


def test_lookback_is_bounded():
    config = MarketRegimeConfig(
        lookback_observations=3,
        minimum_history=2,
    )

    result = RollingRegimeFeatureCalculator(config).calculate([
        row("2026-01-01T00:00:00Z", 100),
        row("2026-01-01T00:01:00Z", 101),
        row("2026-01-01T00:02:00Z", 102),
        row("2026-01-01T00:03:00Z", 103),
        row("2026-01-01T00:04:00Z", 104),
    ])

    assert result[-1].history_count == 3
    assert result[-1].source_first_timestamp == "2026-01-01T00:01:00Z"
    assert result[-1].source_last_timestamp == "2026-01-01T00:03:00Z"
