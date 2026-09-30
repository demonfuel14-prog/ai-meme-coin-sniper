from dataclasses import dataclass

from python.risk_managed_backtest import (
    RiskManagedBacktestRunner,
)
from python.token_risk_backtest import (
    TokenRiskBacktestRunner,
)

PORTFOLIO_RISK_COMPARISON_VERSION = (
    "portfolio_risk_comparison_v1"
)


@dataclass(frozen=True)
class PortfolioRiskComparison:
    version: str
    token_risk_baseline: object
    portfolio_risk_evidence: object
    entry_attempt_delta: int
    realized_pnl_delta_usd: float
    ending_equity_delta_usd: float


class PortfolioRiskComparisonRunner:
    version = PORTFOLIO_RISK_COMPARISON_VERSION

    def run(
        self,
        *,
        dataset_id,
        rows,
        config,
        token_risk_config=None,
        portfolio_risk_config=None,
    ):
        rows = tuple(
            dict(row)
            for row in rows
        )

        baseline = TokenRiskBacktestRunner().run(
            dataset_id=dataset_id,
            rows=rows,
            config=config,
            risk_config=token_risk_config,
        )

        managed = RiskManagedBacktestRunner().run(
            dataset_id=dataset_id,
            rows=rows,
            config=config,
            token_risk_config=token_risk_config,
            portfolio_risk_config=(
                portfolio_risk_config
            ),
        )

        return PortfolioRiskComparison(
            version=self.version,
            token_risk_baseline=baseline,
            portfolio_risk_evidence=managed,
            entry_attempt_delta=(
                managed.result.summary.entry_attempts
                - baseline.result.summary.entry_attempts
            ),
            realized_pnl_delta_usd=(
                managed.result.summary.realized_pnl_usd
                - baseline.result.summary.realized_pnl_usd
            ),
            ending_equity_delta_usd=(
                managed.result.summary.ending_equity_usd
                - baseline.result.summary.ending_equity_usd
            ),
        )
