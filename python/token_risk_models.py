from dataclasses import dataclass

TOKEN_RISK_MODEL_VERSION = "token_risk_model_v1"


@dataclass(frozen=True)
class RiskFinding:
    code: str
    severity: str
    score: int
    observed_value: object
    threshold: object
    description: str


@dataclass(frozen=True)
class TokenRiskAssessment:
    timestamp: str
    address: str
    symbol: str
    risk_score: int
    classification: str
    allowed: bool
    findings: tuple[RiskFinding, ...]
    unavailable_checks: tuple[str, ...]
