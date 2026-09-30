from python.data_integrity_risk import detect_data_integrity_risk
from python.liquidity_risk import detect_liquidity_risk
from python.token_flow_risk import detect_flow_risk
from python.token_risk_config import TokenRiskConfig
from python.token_risk_contract import (
    UNAVAILABLE_RISK_CHECKS,
    validate_token_risk_input,
)
from python.token_risk_models import TokenRiskAssessment
from python.turnover_activity_risk import detect_turnover_activity_risk

TOKEN_RISK_ENGINE_VERSION = "token_risk_engine_v1"


class TokenRiskEngine:
    version = TOKEN_RISK_ENGINE_VERSION

    def __init__(self, config=None):
        self.config = config or TokenRiskConfig()

    def assess(self, row):
        validate_token_risk_input(row)

        findings = list(detect_data_integrity_risk(row))

        if not any(item.severity == "BLOCK" for item in findings):
            findings.extend(detect_liquidity_risk(row, self.config))
            findings.extend(detect_flow_risk(row, self.config))
            findings.extend(
                detect_turnover_activity_risk(row, self.config)
            )

        findings = tuple(
            sorted(findings, key=lambda item: item.code)
        )

        score = min(
            100,
            sum(item.score for item in findings),
        )

        hard_block = any(
            item.severity == "BLOCK"
            for item in findings
        )

        if hard_block or score >= self.config.risk_block_score:
            classification = "BLOCK"
        elif score >= self.config.risk_warn_score:
            classification = "WARN"
        else:
            classification = "PASS"

        return TokenRiskAssessment(
            timestamp=row["timestamp"],
            address=row["address"],
            symbol=row["symbol"],
            risk_score=score,
            classification=classification,
            allowed=classification != "BLOCK",
            findings=findings,
            unavailable_checks=UNAVAILABLE_RISK_CHECKS,
        )
