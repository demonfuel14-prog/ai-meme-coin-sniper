from python.position_portfolio_risk_models import (
    PortfolioRiskSnapshot,
)
from python.portfolio_cash_reserve_risk import (
    calculate_cash_reserve_cap,
)


def snapshot(cash):
    return PortfolioRiskSnapshot(
        cash_usd=cash,
        equity_usd=1000,
        gross_exposure_usd=1000 - cash,
        gross_exposure_pct_equity=(1000 - cash) / 10,
        cash_reserve_pct_equity=cash / 10,
        open_positions=1,
        peak_equity_usd=1000,
        drawdown_usd=0,
        drawdown_pct=0,
    )


def test_reserve_leaves_twenty_percent_cash():
    assert calculate_cash_reserve_cap(
        snapshot(800)
    ) == 600


def test_no_new_spend_when_at_reserve():
    assert calculate_cash_reserve_cap(
        snapshot(200)
    ) == 0


def test_cap_never_negative():
    assert calculate_cash_reserve_cap(
        snapshot(100)
    ) == 0
