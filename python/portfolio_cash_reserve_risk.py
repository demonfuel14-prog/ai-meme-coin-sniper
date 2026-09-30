from python.position_portfolio_risk_config import (
    PositionPortfolioRiskConfig,
)

PORTFOLIO_CASH_RESERVE_RISK_VERSION = (
    "portfolio_cash_reserve_risk_v1"
)


def calculate_cash_reserve_cap(
    snapshot,
    config=None,
):
    config = config or PositionPortfolioRiskConfig()

    equity = float(snapshot.equity_usd)
    cash = float(snapshot.cash_usd)

    if equity <= 0 or cash <= 0:
        return 0.0

    required_reserve = (
        equity
        * config.min_cash_reserve_pct_equity
        / 100.0
    )

    return max(
        0.0,
        cash - required_reserve,
    )
