from python.market_regime_config import MarketRegimeConfig

ACTIVITY_REGIME_VERSION = "activity_regime_v1"


class ActivityRegimeClassifier:
    version = ACTIVITY_REGIME_VERSION

    def __init__(self, config=None):
        self.config = config or MarketRegimeConfig()

    def classify(self, features):
        if (
            features.history_count < self.config.minimum_history
            or features.avg_volume_24h_usd is None
            or features.avg_transactions_24h is None
        ):
            return "INSUFFICIENT"

        volume = features.avg_volume_24h_usd
        transactions = features.avg_transactions_24h

        if (
            volume <= self.config.activity_quiet_volume_max_usd
            and transactions
            <= self.config.activity_quiet_transactions_max
        ):
            return "QUIET"

        if (
            volume >= self.config.activity_elevated_volume_min_usd
            or transactions
            >= self.config.activity_elevated_transactions_min
        ):
            return "ELEVATED"

        return "NORMAL"
