import math

from python.position_portfolio_risk_config import (
    PositionPortfolioRiskConfig,
)

PORTFOLIO_DRAWDOWN_GUARD_VERSION = (
    "portfolio_drawdown_guard_v1"
)


class PortfolioDrawdownGuard:
    version = PORTFOLIO_DRAWDOWN_GUARD_VERSION

    def __init__(self, config=None):
        self.config = (
            config
            or PositionPortfolioRiskConfig()
        )

        self.peak_equity_usd = None

    def observe(self, equity_usd):
        equity = float(equity_usd)

        if not math.isfinite(equity) or equity < 0:
            raise ValueError(
                "equity must be finite and nonnegative"
            )

        if (
            self.peak_equity_usd is None
            or equity > self.peak_equity_usd
        ):
            self.peak_equity_usd = equity

        return self.drawdown_pct(equity)

    def drawdown_pct(self, equity_usd):
        equity = float(equity_usd)

        if self.peak_equity_usd is None:
            return 0.0

        if self.peak_equity_usd <= 0:
            return 0.0

        return max(
            0.0,
            (
                self.peak_equity_usd - equity
            )
            / self.peak_equity_usd
            * 100.0,
        )

    def is_blocked(self, equity_usd):
        return (
            self.drawdown_pct(equity_usd)
            >= self.config.max_portfolio_drawdown_pct
        )
