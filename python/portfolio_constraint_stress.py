from dataclasses import dataclass
import math


PORTFOLIO_CONSTRAINT_STRESS_VERSION = (
    "portfolio_constraint_stress_v1"
)


@dataclass(frozen=True)
class PortfolioConstraintResult:
    total_equity_usd: float
    gross_exposure_usd: float
    cash_usd: float
    exposure_pct: float
    cash_reserve_pct: float
    exposure_ok: bool
    reserve_ok: bool


def evaluate_portfolio_constraints(
    *,
    total_equity_usd: float,
    gross_exposure_usd: float,
    cash_usd: float,
    max_exposure_pct: float,
    min_cash_reserve_pct: float,
) -> PortfolioConstraintResult:
    values = (
        total_equity_usd,
        gross_exposure_usd,
        cash_usd,
        max_exposure_pct,
        min_cash_reserve_pct,
    )

    if not all(
        math.isfinite(value)
        for value in values
    ):
        raise ValueError(
            "inputs must be finite"
        )

    if (
        total_equity_usd <= 0
        or gross_exposure_usd < 0
        or cash_usd < 0
    ):
        raise ValueError(
            "invalid portfolio values"
        )

    exposure = (
        gross_exposure_usd
        / total_equity_usd
        * 100
    )

    reserve = (
        cash_usd
        / total_equity_usd
        * 100
    )

    return PortfolioConstraintResult(
        total_equity_usd=total_equity_usd,
        gross_exposure_usd=gross_exposure_usd,
        cash_usd=cash_usd,
        exposure_pct=exposure,
        cash_reserve_pct=reserve,
        exposure_ok=(
            exposure
            <= max_exposure_pct
        ),
        reserve_ok=(
            reserve
            >= min_cash_reserve_pct
        ),
    )
