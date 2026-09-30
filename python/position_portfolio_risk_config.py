from dataclasses import asdict, dataclass
import math

POSITION_PORTFOLIO_RISK_CONFIG_VERSION = (
    "position_portfolio_risk_config_v1"
)


@dataclass(frozen=True)
class PositionPortfolioRiskConfig:
    max_single_position_pct_equity: float = 20.0
    max_gross_exposure_pct_equity: float = 60.0
    min_cash_reserve_pct_equity: float = 20.0
    max_loss_budget_pct_equity: float = 2.0
    max_portfolio_drawdown_pct: float = 15.0

    def __post_init__(self):
        values = (
            self.max_single_position_pct_equity,
            self.max_gross_exposure_pct_equity,
            self.min_cash_reserve_pct_equity,
            self.max_loss_budget_pct_equity,
            self.max_portfolio_drawdown_pct,
        )

        if any(
            not math.isfinite(float(value))
            for value in values
        ):
            raise ValueError(
                "portfolio risk thresholds must be finite"
            )

        if not (
            0 < self.max_single_position_pct_equity <= 100
        ):
            raise ValueError(
                "invalid single-position exposure limit"
            )

        if not (
            self.max_single_position_pct_equity
            <= self.max_gross_exposure_pct_equity
            <= 100
        ):
            raise ValueError(
                "invalid gross exposure limit"
            )

        if not (
            0 <= self.min_cash_reserve_pct_equity < 100
        ):
            raise ValueError(
                "invalid minimum cash reserve"
            )

        if not (
            0 < self.max_loss_budget_pct_equity <= 100
        ):
            raise ValueError(
                "invalid loss budget"
            )

        if not (
            0 < self.max_portfolio_drawdown_pct < 100
        ):
            raise ValueError(
                "invalid portfolio drawdown limit"
            )

    def to_dict(self):
        return asdict(self)
