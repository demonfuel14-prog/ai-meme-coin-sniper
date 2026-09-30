from dataclasses import dataclass

from python.token_risk_engine import TokenRiskEngine

TOKEN_RISK_GATE_VERSION = "token_risk_gate_v1"


@dataclass(frozen=True)
class TokenRiskDecision:
    assessment: object
    entry_allowed: bool


class TokenRiskGate:
    version = TOKEN_RISK_GATE_VERSION

    def __init__(self, engine=None):
        self.engine = engine or TokenRiskEngine()

    def evaluate(self, row):
        assessment = self.engine.assess(row)

        return TokenRiskDecision(
            assessment=assessment,
            entry_allowed=assessment.allowed,
        )
