from python.market_regime_config import MarketRegimeConfig

VOLATILITY_REGIME_VERSION = "volatility_regime_v1"


class VolatilityRegimeClassifier:
    version = VOLATILITY_REGIME_VERSION

    def __init__(self, config=None):
        self.config = config or MarketRegimeConfig()

    def classify(self, features):
        if (
            features.history_count < self.config.minimum_history
            or features.return_volatility_pct is None
        ):
            return "INSUFFICIENT"

        value = features.return_volatility_pct

        if value <= self.config.volatility_low_max_pct:
            return "LOW"

        if value >= self.config.volatility_high_min_pct:
            return "HIGH"

        return "NORMAL"
