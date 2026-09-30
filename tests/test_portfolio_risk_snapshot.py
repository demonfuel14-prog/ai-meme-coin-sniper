from types import SimpleNamespace

from python.backtest_portfolio import BacktestPortfolio
from python.portfolio_risk_snapshot import (
    build_portfolio_risk_snapshot,
)


def test_cash_only_snapshot():
    portfolio = BacktestPortfolio(1000)

    result = build_portfolio_risk_snapshot(
        portfolio,
        {},
    )

    assert result.cash_usd == 1000
    assert result.equity_usd == 1000
    assert result.gross_exposure_usd == 0
    assert result.open_positions == 0
    assert result.drawdown_pct == 0


def test_open_position_mark_to_market_snapshot():
    portfolio = BacktestPortfolio(1000)
    portfolio.cash_usd = 800
    portfolio.positions["token"] = SimpleNamespace(
        quantity=100,
    )

    result = build_portfolio_risk_snapshot(
        portfolio,
        {"token": 2},
        peak_equity_usd=1100,
    )

    assert result.gross_exposure_usd == 200
    assert result.equity_usd == 1000
    assert result.peak_equity_usd == 1100
    assert result.drawdown_usd == 100


def test_snapshot_is_deterministic():
    portfolio = BacktestPortfolio(1000)

    assert (
        build_portfolio_risk_snapshot(portfolio, {})
        == build_portfolio_risk_snapshot(portfolio, {})
    )
