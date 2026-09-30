from types import SimpleNamespace

from python.advanced_backtest_engine import (
    AdvancedBacktestEngine,
)
from python.advanced_backtest_models import (
    AdvancedBacktestConfig,
)


class AlwaysPassStrategy:
    def evaluate(self, row, *, score_threshold):
        return SimpleNamespace(
            score=100,
            passes_entry=True,
        )


class BlockingPortfolioRiskManager:
    def __init__(self):
        self.observations = 0
        self.decisions = 0

    def observe_portfolio(self, portfolio, prices):
        self.observations += 1

    def evaluate_entry(
        self,
        *,
        timestamp,
        address,
        portfolio,
        prices,
        proposed_entry_usd,
        stop_loss_pct,
    ):
        self.decisions += 1

        return SimpleNamespace(
            approved_entry_usd=0.0,
        )


def row(timestamp):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1.0,
        "liquidity_usd": 50000,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_optional_portfolio_risk_manager_can_block_entry():
    manager = BlockingPortfolioRiskManager()

    result = AdvancedBacktestEngine(
        strategy_adapter=AlwaysPassStrategy(),
        portfolio_risk_manager=manager,
    ).run(
        dataset_id="portfolio-risk-engine-test",
        rows=[
            row("2026-01-01T00:00:00Z"),
        ],
        config=AdvancedBacktestConfig(),
    )

    assert manager.observations == 1
    assert manager.decisions == 1
    assert result.summary.entry_attempts == 0
    assert result.summary.open_positions == 0


def test_engine_remains_usable_without_portfolio_risk_manager():
    engine = AdvancedBacktestEngine(
        strategy_adapter=AlwaysPassStrategy(),
    )

    result = engine.run(
        dataset_id="no-manager-test",
        rows=[
            row("2026-01-01T00:00:00Z"),
        ],
        config=AdvancedBacktestConfig(),
    )

    assert result.summary.observations_processed == 1
