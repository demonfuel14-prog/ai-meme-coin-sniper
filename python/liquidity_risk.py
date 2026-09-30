from python.token_risk_config import TokenRiskConfig
from python.token_risk_models import RiskFinding

LIQUIDITY_RISK_VERSION = "liquidity_risk_v1"


def detect_liquidity_risk(row, config=None):
    config = config or TokenRiskConfig()
    liquidity = float(row["liquidity_usd"])

    if liquidity < config.liquidity_hard_block_usd:
        return (
            RiskFinding(
                code="CRITICAL_LOW_LIQUIDITY",
                severity="BLOCK",
                score=60,
                observed_value=liquidity,
                threshold=config.liquidity_hard_block_usd,
                description="Observed liquidity is below the hard risk floor.",
            ),
        )

    if liquidity < config.liquidity_warning_usd:
        return (
            RiskFinding(
                code="LOW_LIQUIDITY",
                severity="WARN",
                score=30,
                observed_value=liquidity,
                threshold=config.liquidity_warning_usd,
                description="Observed liquidity is below the warning threshold.",
            ),
        )

    return ()
