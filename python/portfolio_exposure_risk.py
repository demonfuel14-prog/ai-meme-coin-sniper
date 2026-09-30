from python.position_portfolio_risk_config import (
    PositionPortfolioRiskConfig,
)
from python.position_portfolio_risk_models import (
    PortfolioExposureCaps,
)

PORTFOLIO_EXPOSURE_RISK_VERSION = (
    "portfolio_exposure_risk_v1"
)


def calculate_exposure_caps(
    snapshot,
    config=None,
):
    config = config or PositionPortfolioRiskConfig()

    equity = float(snapshot.equity_usd)

    if equity <= 0:
        return PortfolioExposureCaps(
            single_position_cap_usd=0.0,
            gross_remaining_cap_usd=0.0,
        )

    single_cap = (
        equity
        * config.max_single_position_pct_equity
        / 100.0
    )

    gross_limit = (
        equity
        * config.max_gross_exposure_pct_equity
        / 100.0
    )

    gross_remaining = max(
        0.0,
        gross_limit
        - float(snapshot.gross_exposure_usd),
    )

    return PortfolioExposureCaps(
        single_position_cap_usd=single_cap,
        gross_remaining_cap_usd=gross_remaining,
    )
