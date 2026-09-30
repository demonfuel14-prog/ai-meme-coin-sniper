from dataclasses import dataclass

from python.backtest_strategy_adapter import HistoricalStrategyAdapter
from python.token_risk_gate import TokenRiskGate

RISK_FILTERED_STRATEGY_VERSION = "risk_filtered_strategy_v1"


@dataclass(frozen=True)
class RiskFilteredSignal:
    base_signal: object
    risk_decision: object

    @property
    def passes_entry(self):
        return (
            bool(self.base_signal.passes_entry)
            and self.risk_decision.entry_allowed
        )

    @property
    def score(self):
        return getattr(self.base_signal, "score", None)


class RiskFilteredStrategyAdapter:
    version = RISK_FILTERED_STRATEGY_VERSION

    def __init__(self, base_strategy=None, risk_gate=None):
        self.base_strategy = (
            base_strategy or HistoricalStrategyAdapter()
        )
        self.risk_gate = risk_gate or TokenRiskGate()

    def evaluate(self, row, *, score_threshold):
        base_signal = self.base_strategy.evaluate(
            row,
            score_threshold=score_threshold,
        )

        risk_decision = self.risk_gate.evaluate(row)

        return RiskFilteredSignal(
            base_signal=base_signal,
            risk_decision=risk_decision,
        )
