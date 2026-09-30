from python.backtest_portfolio import BacktestPortfolio
from python.portfolio_risk_manager import (
    PortfolioRiskManager,
)


class FakePortfolio:
    def __init__(self, equity):
        self.cash_usd = equity
        self.positions = {}
        self._equity = equity

    def equity_usd(self, prices):
        return self._equity


def test_large_entry_is_capped():
    portfolio = BacktestPortfolio(1000)
    manager = PortfolioRiskManager()

    manager.observe_portfolio(
        portfolio,
        {},
    )

    decision = manager.evaluate_entry(
        timestamp="2026-01-01T00:00:00Z",
        address="token",
        portfolio=portfolio,
        prices={},
        proposed_entry_usd=500,
        stop_loss_pct=7.5,
    )

    assert decision.classification == "CAP"
    assert decision.approved_entry_usd == 200
    assert "SINGLE_POSITION_CONCENTRATION" in decision.reasons


def test_small_entry_allowed():
    portfolio = BacktestPortfolio(1000)
    manager = PortfolioRiskManager()

    manager.observe_portfolio(
        portfolio,
        {},
    )

    decision = manager.evaluate_entry(
        timestamp="2026-01-01T00:00:00Z",
        address="token",
        portfolio=portfolio,
        prices={},
        proposed_entry_usd=100,
        stop_loss_pct=7.5,
    )

    assert decision.classification == "ALLOW"
    assert decision.approved_entry_usd == 100


def test_drawdown_blocks_new_entry():
    manager = PortfolioRiskManager()

    manager.drawdown_guard.observe(1000)

    portfolio = FakePortfolio(800)

    decision = manager.evaluate_entry(
        timestamp="2026-01-01T00:01:00Z",
        address="token",
        portfolio=portfolio,
        prices={},
        proposed_entry_usd=100,
        stop_loss_pct=7.5,
    )

    assert decision.classification == "BLOCK"
    assert decision.approved_entry_usd == 0
    assert decision.reasons == (
        "MAX_PORTFOLIO_DRAWDOWN",
    )


def test_decisions_are_recorded():
    portfolio = BacktestPortfolio(1000)
    manager = PortfolioRiskManager()

    manager.observe_portfolio(portfolio, {})

    manager.evaluate_entry(
        timestamp="2026-01-01T00:00:00Z",
        address="token",
        portfolio=portfolio,
        prices={},
        proposed_entry_usd=100,
        stop_loss_pct=7.5,
    )

    assert len(manager.decisions) == 1
