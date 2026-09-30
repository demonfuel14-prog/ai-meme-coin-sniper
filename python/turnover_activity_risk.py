from python.token_risk_config import TokenRiskConfig
from python.token_risk_models import RiskFinding

TURNOVER_RISK_VERSION = "turnover_activity_risk_v1"


def detect_turnover_activity_risk(row, config=None):
    config = config or TokenRiskConfig()

    liquidity = float(row["liquidity_usd"])
    volume = float(row["volume_24h_usd"])
    transactions = int(row["buys_24h"]) + int(row["sells_24h"])

    findings = []

    if liquidity > 0:
        turnover = volume / liquidity

        if turnover >= config.turnover_block:
            findings.append(
                RiskFinding(
                    code="EXTREME_TURNOVER",
                    severity="BLOCK",
                    score=35,
                    observed_value=turnover,
                    threshold=config.turnover_block,
                    description="Volume-to-liquidity turnover is extreme.",
                )
            )
        elif turnover >= config.turnover_warning:
            findings.append(
                RiskFinding(
                    code="HIGH_TURNOVER",
                    severity="WARN",
                    score=20,
                    observed_value=turnover,
                    threshold=config.turnover_warning,
                    description="Volume-to-liquidity turnover is elevated.",
                )
            )

    if transactions >= config.transactions_block:
        findings.append(
            RiskFinding(
                code="EXTREME_TRANSACTION_ACTIVITY",
                severity="BLOCK",
                score=35,
                observed_value=transactions,
                threshold=config.transactions_block,
                description="Transaction activity exceeds the hard threshold.",
            )
        )
    elif transactions >= config.transactions_warning:
        findings.append(
            RiskFinding(
                code="HIGH_TRANSACTION_ACTIVITY",
                severity="WARN",
                score=20,
                observed_value=transactions,
                threshold=config.transactions_warning,
                description="Transaction activity is unusually elevated.",
            )
        )

    return tuple(findings)
