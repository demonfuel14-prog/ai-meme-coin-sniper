from python.portfolio_drawdown_guard import (
    PortfolioDrawdownGuard,
)


def test_peak_tracks_highest_equity():
    guard = PortfolioDrawdownGuard()

    guard.observe(1000)
    guard.observe(1100)
    guard.observe(1050)

    assert guard.peak_equity_usd == 1100


def test_drawdown_calculation():
    guard = PortfolioDrawdownGuard()

    guard.observe(1000)

    assert guard.drawdown_pct(900) == 10


def test_default_fifteen_percent_drawdown_blocks():
    guard = PortfolioDrawdownGuard()

    guard.observe(1000)

    assert guard.is_blocked(850)
    assert not guard.is_blocked(851)


def test_drawdown_guard_does_not_reduce_peak():
    guard = PortfolioDrawdownGuard()

    guard.observe(1000)
    guard.observe(800)

    assert guard.peak_equity_usd == 1000
