import math

from python.position_portfolio_risk_config import (
    PositionPortfolioRiskConfig,
)

POSITION_LOSS_BUDGET_VERSION = (
    "position_loss_budget_v1"
)


def calculate_loss_budget_cap(
    *,
    equity_usd,
    stop_loss_pct,
    config=None,
):
    config = config or PositionPortfolioRiskConfig()

    equity = float(equity_usd)
    stop = float(stop_loss_pct)

    if not math.isfinite(equity) or equity < 0:
        raise ValueError(
            "equity must be finite and nonnegative"
        )

    if not math.isfinite(stop) or stop <= 0:
        raise ValueError(
            "stop loss must be positive and finite"
        )

    if equity == 0:
        return 0.0

    risk_budget_usd = (
        equity
        * config.max_loss_budget_pct_equity
        / 100.0
    )

    return (
        risk_budget_usd
        / (stop / 100.0)
    )
