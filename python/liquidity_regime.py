from python.market_regime_config import MarketRegimeConfig

LIQUIDITY_REGIME_VERSION = "liquidity_regime_v1"


class LiquidityRegimeClassifier:
    version = LIQUIDITY_REGIME_VERSION

    def __init__(self, config=None):
        self.config = config or MarketRegimeConfig()

    def classify(self, features):
        if (
            features.history_count < self.config.minimum_history
            or features.avg_liquidity_usd is None
        ):
            return "INSUFFICIENT"

        value = features.avg_liquidity_usd

        if value <= self.config.liquidity_thin_max_usd:
            return "THIN"

        if value >= self.config.liquidity_deep_min_usd:
            return "DEEP"

        return "NORMAL"
