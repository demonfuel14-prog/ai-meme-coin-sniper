from dataclasses import asdict, dataclass
import math

TOKEN_RISK_CONFIG_VERSION = "token_risk_config_v1"


@dataclass(frozen=True)
class TokenRiskConfig:
    liquidity_hard_block_usd: float = 5000.0
    liquidity_warning_usd: float = 15000.0

    sell_buy_ratio_warning: float = 1.50
    sell_buy_ratio_block: float = 3.00

    turnover_warning: float = 10.0
    turnover_block: float = 25.0

    transactions_warning: int = 5000
    transactions_block: int = 20000

    risk_warn_score: int = 30
    risk_block_score: int = 60

    def __post_init__(self):
        numeric = (
            self.liquidity_hard_block_usd,
            self.liquidity_warning_usd,
            self.sell_buy_ratio_warning,
            self.sell_buy_ratio_block,
            self.turnover_warning,
            self.turnover_block,
        )

        if any(not math.isfinite(float(v)) for v in numeric):
            raise ValueError("risk thresholds must be finite")

        if not (
            0 <= self.liquidity_hard_block_usd
            < self.liquidity_warning_usd
        ):
            raise ValueError("invalid liquidity thresholds")

        if not (
            1 <= self.sell_buy_ratio_warning
            < self.sell_buy_ratio_block
        ):
            raise ValueError("invalid flow thresholds")

        if not (
            0 < self.turnover_warning
            < self.turnover_block
        ):
            raise ValueError("invalid turnover thresholds")

        if not (
            0 < self.transactions_warning
            < self.transactions_block
        ):
            raise ValueError("invalid transaction thresholds")

        if not (
            0 <= self.risk_warn_score
            < self.risk_block_score
            <= 100
        ):
            raise ValueError("invalid risk-score thresholds")

    def to_dict(self):
        return asdict(self)
