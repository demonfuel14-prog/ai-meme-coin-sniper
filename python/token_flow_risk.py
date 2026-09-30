from python.token_risk_config import TokenRiskConfig
from python.token_risk_models import RiskFinding

FLOW_RISK_VERSION = "token_flow_risk_v1"


def detect_flow_risk(row, config=None):
    config = config or TokenRiskConfig()

    buys = float(row["buys_24h"])
    sells = float(row["sells_24h"])

    if buys == 0 and sells > 0:
        return (
            RiskFinding(
                code="SELLS_WITHOUT_BUYS",
                severity="BLOCK",
                score=60,
                observed_value=sells,
                threshold="buys > 0",
                description="Sell activity exists with no observed buys.",
            ),
        )

    if buys <= 0:
        return ()

    ratio = sells / buys

    if ratio >= config.sell_buy_ratio_block:
        return (
            RiskFinding(
                code="EXTREME_SELL_PRESSURE",
                severity="BLOCK",
                score=60,
                observed_value=ratio,
                threshold=config.sell_buy_ratio_block,
                description="Sell-to-buy ratio exceeds the hard threshold.",
            ),
        )

    if ratio >= config.sell_buy_ratio_warning:
        return (
            RiskFinding(
                code="HIGH_SELL_PRESSURE",
                severity="WARN",
                score=30,
                observed_value=ratio,
                threshold=config.sell_buy_ratio_warning,
                description="Sell-to-buy ratio exceeds the warning threshold.",
            ),
        )

    return ()
