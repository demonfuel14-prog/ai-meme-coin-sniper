import math

from python.position_portfolio_risk_models import (
    PortfolioRiskSnapshot,
)

PORTFOLIO_RISK_SNAPSHOT_VERSION = (
    "portfolio_risk_snapshot_v1"
)


def build_portfolio_risk_snapshot(
    portfolio,
    prices,
    *,
    peak_equity_usd=None,
):
    equity = float(portfolio.equity_usd(prices))
    cash = float(portfolio.cash_usd)

    if not math.isfinite(equity) or equity < 0:
        raise ValueError(
            "portfolio equity must be finite and nonnegative"
        )

    if not math.isfinite(cash):
        raise ValueError(
            "portfolio cash must be finite"
        )

    gross_exposure = 0.0

    for address, position in portfolio.positions.items():
        if address not in prices:
            raise ValueError(
                f"missing mark price for {address}"
            )

        mark = float(prices[address])

        if not math.isfinite(mark) or mark <= 0:
            raise ValueError(
                f"invalid mark price for {address}"
            )

        gross_exposure += (
            float(position.quantity) * mark
        )

    if peak_equity_usd is None:
        peak = equity
    else:
        peak = max(
            float(peak_equity_usd),
            equity,
        )

    drawdown = max(0.0, peak - equity)

    if peak > 0:
        drawdown_pct = drawdown / peak * 100.0
    else:
        drawdown_pct = 0.0

    if equity > 0:
        exposure_pct = (
            gross_exposure / equity * 100.0
        )
        cash_pct = cash / equity * 100.0
    else:
        exposure_pct = 0.0
        cash_pct = 0.0

    return PortfolioRiskSnapshot(
        cash_usd=cash,
        equity_usd=equity,
        gross_exposure_usd=gross_exposure,
        gross_exposure_pct_equity=exposure_pct,
        cash_reserve_pct_equity=cash_pct,
        open_positions=len(portfolio.positions),
        peak_equity_usd=peak,
        drawdown_usd=drawdown,
        drawdown_pct=drawdown_pct,
    )
