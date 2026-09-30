from python.advanced_backtest_models import AdvancedBacktestConfig
from python.regime_backtest import RegimeBacktestRunner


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


def test_regime_backtest_preserves_base_observation_count():
    rows = [
        row("2026-01-01T00:00:00Z", 1.0),
        row("2026-01-01T00:01:00Z", 1.25),
        row("2026-01-01T00:02:00Z", 1.0),
        row("2026-01-01T00:03:00Z", 1.25),
    ]

    evidence = RegimeBacktestRunner().run(
        dataset_id="regime-test",
        rows=rows,
        config=AdvancedBacktestConfig(),
    )

    assert (
        evidence.base_result.summary.observations_processed
        == len(rows)
    )
    assert len(evidence.regimes) == len(rows)


def test_regime_backtest_is_deterministic():
    rows = [
        row("2026-01-01T00:00:00Z", 1.0),
        row("2026-01-01T00:01:00Z", 1.25),
    ]

    kwargs = dict(
        dataset_id="regime-test",
        rows=rows,
        config=AdvancedBacktestConfig(),
    )

    runner = RegimeBacktestRunner()

    assert runner.run(**kwargs) == runner.run(**kwargs)
