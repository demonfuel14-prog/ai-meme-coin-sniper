from python.market_regime_config import MarketRegimeConfig

TREND_REGIME_VERSION = "trend_regime_v1"


class TrendRegimeClassifier:
    version = TREND_REGIME_VERSION

    def __init__(self, config=None):
        self.config = config or MarketRegimeConfig()

    def classify(self, features):
        if (
            features.history_count < self.config.minimum_history
            or features.trend_return_pct is None
        ):
            return "INSUFFICIENT"

        value = features.trend_return_pct

        if value <= self.config.trend_bearish_max_pct:
            return "BEARISH"

        if value >= self.config.trend_bullish_min_pct:
            return "BULLISH"

        return "SIDEWAYS"
