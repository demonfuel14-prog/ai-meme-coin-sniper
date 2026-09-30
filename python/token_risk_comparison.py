from dataclasses import dataclass

from python.advanced_backtest_engine import AdvancedBacktestEngine
from python.token_risk_backtest import TokenRiskBacktestRunner

TOKEN_RISK_COMPARISON_VERSION = "token_risk_comparison_v1"


@dataclass(frozen=True)
class TokenRiskComparison:
    version: str
    baseline_result: object
    filtered_evidence: object
    entry_attempt_delta: int
    realized_pnl_delta_usd: float
    ending_equity_delta_usd: float


class TokenRiskComparisonRunner:
    version = TOKEN_RISK_COMPARISON_VERSION

    def run(
        self,
        *,
        dataset_id,
        rows,
        config,
        risk_config=None,
    ):
        rows = tuple(dict(row) for row in rows)

        baseline = AdvancedBacktestEngine().run(
            dataset_id=dataset_id,
            rows=rows,
            config=config,
        )

        filtered = TokenRiskBacktestRunner().run(
            dataset_id=dataset_id,
            rows=rows,
            config=config,
            risk_config=risk_config,
        )

        return TokenRiskComparison(
            version=self.version,
            baseline_result=baseline,
            filtered_evidence=filtered,
            entry_attempt_delta=(
                filtered.result.summary.entry_attempts
                - baseline.summary.entry_attempts
            ),
            realized_pnl_delta_usd=(
                filtered.result.summary.realized_pnl_usd
                - baseline.summary.realized_pnl_usd
            ),
            ending_equity_delta_usd=(
                filtered.result.summary.ending_equity_usd
                - baseline.summary.ending_equity_usd
            ),
        )
