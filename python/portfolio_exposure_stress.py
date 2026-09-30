from dataclasses import dataclass, replace

from python.portfolio_risk_comparison import (
    PortfolioRiskComparisonRunner,
)

PORTFOLIO_EXPOSURE_STRESS_VERSION = (
    "portfolio_exposure_stress_v1"
)


@dataclass(frozen=True)
class PortfolioExposureScenario:
    name: str
    max_single_position_pct_equity: float | None = None
    max_gross_exposure_pct_equity: float | None = None
    min_cash_reserve_pct_equity: float | None = None
    max_loss_budget_pct_equity: float | None = None


@dataclass(frozen=True)
class PortfolioExposureScenarioResult:
    scenario: PortfolioExposureScenario
    comparison: object


class PortfolioExposureStressRunner:
    version = PORTFOLIO_EXPOSURE_STRESS_VERSION

    def run(
        self,
        *,
        dataset_id,
        rows,
        backtest_config,
        base_portfolio_risk_config,
        scenarios,
        token_risk_config=None,
    ):
        output = []

        for scenario in tuple(scenarios):
            changes = {}

            for field in (
                "max_single_position_pct_equity",
                "max_gross_exposure_pct_equity",
                "min_cash_reserve_pct_equity",
                "max_loss_budget_pct_equity",
            ):
                value = getattr(
                    scenario,
                    field,
                )

                if value is not None:
                    changes[field] = value

            risk_config = replace(
                base_portfolio_risk_config,
                **changes,
            )

            comparison = (
                PortfolioRiskComparisonRunner().run(
                    dataset_id=dataset_id,
                    rows=rows,
                    config=backtest_config,
                    token_risk_config=token_risk_config,
                    portfolio_risk_config=risk_config,
                )
            )

            output.append(
                PortfolioExposureScenarioResult(
                    scenario=scenario,
                    comparison=comparison,
                )
            )

        return tuple(output)
