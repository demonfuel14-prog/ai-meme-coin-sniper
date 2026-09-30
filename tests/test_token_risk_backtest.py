from python.advanced_backtest_models import AdvancedBacktestConfig
from python.token_risk_backtest import TokenRiskBacktestRunner


def row(timestamp, liquidity):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1,
        "liquidity_usd": liquidity,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_all_observations_are_assessed():
    rows = [
        row("2026-01-01T00:00:00Z", 50000),
        row("2026-01-01T00:01:00Z", 1000),
    ]

    evidence = TokenRiskBacktestRunner().run(
        dataset_id="risk-test",
        rows=rows,
        config=AdvancedBacktestConfig(),
    )

    assert len(evidence.assessments) == 2
    assert evidence.blocked_count == 1
    assert evidence.result.summary.observations_processed == 2


def test_risk_backtest_is_deterministic():
    kwargs = dict(
        dataset_id="risk-test",
        rows=[
            row("2026-01-01T00:00:00Z", 50000),
            row("2026-01-01T00:01:00Z", 50000),
        ],
        config=AdvancedBacktestConfig(),
    )

    runner = TokenRiskBacktestRunner()

    assert runner.run(**kwargs) == runner.run(**kwargs)
