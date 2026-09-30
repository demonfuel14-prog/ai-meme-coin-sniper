from dataclasses import dataclass

from python.advanced_backtest_engine import (
    AdvancedBacktestEngine,
)
from python.portfolio_risk_manager import (
    PortfolioRiskManager,
)
from python.position_portfolio_risk_config import (
    PositionPortfolioRiskConfig,
)
from python.risk_filtered_strategy import (
    RiskFilteredStrategyAdapter,
)
from python.token_risk_config import TokenRiskConfig
from python.token_risk_engine import TokenRiskEngine
from python.token_risk_gate import TokenRiskGate

RISK_MANAGED_BACKTEST_VERSION = (
    "risk_managed_backtest_v1"
)


@dataclass(frozen=True)
class RiskManagedBacktestEvidence:
    version: str
    result: object
    portfolio_risk_decisions: tuple
    portfolio_snapshots: tuple
    allowed_entries: int
    capped_entries: int
    blocked_entries: int


class RiskManagedBacktestRunner:
    version = RISK_MANAGED_BACKTEST_VERSION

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

        token_engine = TokenRiskEngine(
            token_risk_config
            or TokenRiskConfig()
        )

        strategy = RiskFilteredStrategyAdapter(
            risk_gate=TokenRiskGate(
                token_engine
            )
        )

        portfolio_manager = PortfolioRiskManager(
            portfolio_risk_config
            or PositionPortfolioRiskConfig()
        )

        result = AdvancedBacktestEngine(
            strategy_adapter=strategy,
            portfolio_risk_manager=portfolio_manager,
        ).run(
            dataset_id=dataset_id,
            rows=rows,
            config=config,
        )

        decisions = tuple(
            portfolio_manager.decisions
        )

        return RiskManagedBacktestEvidence(
            version=self.version,
            result=result,
            portfolio_risk_decisions=decisions,
            portfolio_snapshots=tuple(
                portfolio_manager.snapshots
            ),
            allowed_entries=sum(
                item.classification == "ALLOW"
                for item in decisions
            ),
            capped_entries=sum(
                item.classification == "CAP"
                for item in decisions
            ),
            blocked_entries=sum(
                item.classification == "BLOCK"
                for item in decisions
            ),
        )
