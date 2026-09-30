from python.regime_features import RollingRegimeFeatureCalculator
from python.regime_lookahead_guard import (
    assert_future_invariance,
    validate_feature_snapshots,
)


def row(timestamp, price, liquidity=50000):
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


def test_future_observations_cannot_change_past_features():
    calculator = RollingRegimeFeatureCalculator()

    assert assert_future_invariance(
        calculator,
        prefix_rows=[
            row("2026-01-01T00:00:00Z", 100),
            row("2026-01-01T00:01:00Z", 101),
            row("2026-01-01T00:02:00Z", 102),
        ],
        future_rows=[
            row(
                "2026-01-01T00:03:00Z",
                999999,
                liquidity=999999999,
            ),
        ],
    )


def test_all_historical_sources_precede_observation():
    snapshots = RollingRegimeFeatureCalculator().calculate([
        row("2026-01-01T00:00:00Z", 100),
        row("2026-01-01T00:01:00Z", 101),
        row("2026-01-01T00:02:00Z", 102),
    ])

    assert validate_feature_snapshots(snapshots)
