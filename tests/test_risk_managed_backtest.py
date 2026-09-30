from python.advanced_backtest_models import (
    AdvancedBacktestConfig,
)
from python.position_portfolio_risk_config import (
    PositionPortfolioRiskConfig,
)
from python.risk_managed_backtest import (
    RiskManagedBacktestRunner,
)


def row(timestamp, address="token"):
    return {
        "timestamp": timestamp,
        "address": address,
        "name": "Token",
        "symbol": "TOK",
        "price": 1.0,
        "liquidity_usd": 50000,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_large_base_position_is_portfolio_capped():
    evidence = RiskManagedBacktestRunner().run(
        dataset_id="phase11-cap-test",
        rows=[
            row("2026-01-01T00:00:00Z"),
        ],
        config=AdvancedBacktestConfig(
            position_size_usd=500,
        ),
        portfolio_risk_config=(
            PositionPortfolioRiskConfig(
                max_single_position_pct_equity=10,
                max_gross_exposure_pct_equity=60,
            )
        ),
    )

    assert len(
        evidence.portfolio_risk_decisions
    ) == 1

    decision = (
        evidence.portfolio_risk_decisions[0]
    )

    assert decision.classification == "CAP"
    assert decision.approved_entry_usd <= 100


def test_runner_is_deterministic():
    kwargs = dict(
        dataset_id="phase11-determinism",
        rows=[
            row("2026-01-01T00:00:00Z"),
            row("2026-01-01T00:01:00Z"),
        ],
        config=AdvancedBacktestConfig(),
    )

    runner = RiskManagedBacktestRunner()

    assert runner.run(**kwargs) == runner.run(**kwargs)
