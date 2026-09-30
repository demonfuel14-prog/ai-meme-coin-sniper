from dataclasses import dataclass

from python.advanced_backtest_engine import AdvancedBacktestEngine
from python.multi_token_chronological_replay import MultiTokenChronologicalReplay
from python.risk_filtered_strategy import RiskFilteredStrategyAdapter
from python.token_risk_config import TokenRiskConfig
from python.token_risk_engine import TokenRiskEngine
from python.token_risk_gate import TokenRiskGate

TOKEN_RISK_BACKTEST_VERSION = "token_risk_backtest_v1"


@dataclass(frozen=True)
class TokenRiskBacktestEvidence:
    version: str
    result: object
    assessments: tuple
    pass_count: int
    warn_count: int
    blocked_count: int


class TokenRiskBacktestRunner:
    version = TOKEN_RISK_BACKTEST_VERSION

    def run(
        self,
        *,
        dataset_id,
        rows,
        config,
        risk_config=None,
    ):
        rows = tuple(dict(row) for row in rows)

        risk_engine = TokenRiskEngine(
            risk_config or TokenRiskConfig()
        )

        gate = TokenRiskGate(risk_engine)

        assessments = tuple(
            gate.evaluate(event.row).assessment
            for event in MultiTokenChronologicalReplay(rows)
        )

        strategy = RiskFilteredStrategyAdapter(
            risk_gate=gate,
        )

        result = AdvancedBacktestEngine(
            strategy_adapter=strategy,
        ).run(
            dataset_id=dataset_id,
            rows=rows,
            config=config,
        )

        return TokenRiskBacktestEvidence(
            version=self.version,
            result=result,
            assessments=assessments,
            pass_count=sum(
                item.classification == "PASS"
                for item in assessments
            ),
            warn_count=sum(
                item.classification == "WARN"
                for item in assessments
            ),
            blocked_count=sum(
                item.classification == "BLOCK"
                for item in assessments
            ),
        )
