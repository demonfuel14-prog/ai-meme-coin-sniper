from dataclasses import dataclass, replace

from python.risk_managed_backtest import (
    RiskManagedBacktestRunner,
)

PORTFOLIO_DRAWDOWN_STRESS_VERSION = (
    "portfolio_drawdown_stress_v1"
)


@dataclass(frozen=True)
class PortfolioDrawdownScenario:
    name: str
    max_portfolio_drawdown_pct: float


@dataclass(frozen=True)
class PortfolioDrawdownScenarioResult:
    scenario: PortfolioDrawdownScenario
    evidence: object


class PortfolioDrawdownStressRunner:
    version = PORTFOLIO_DRAWDOWN_STRESS_VERSION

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
            risk_config = replace(
                base_portfolio_risk_config,
                max_portfolio_drawdown_pct=(
                    scenario.max_portfolio_drawdown_pct
                ),
            )

            evidence = RiskManagedBacktestRunner().run(
                dataset_id=dataset_id,
                rows=rows,
                config=backtest_config,
                token_risk_config=token_risk_config,
                portfolio_risk_config=risk_config,
            )

            output.append(
                PortfolioDrawdownScenarioResult(
                    scenario=scenario,
                    evidence=evidence,
                )
            )

        return tuple(output)
