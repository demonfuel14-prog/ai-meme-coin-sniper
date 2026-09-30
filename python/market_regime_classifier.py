from dataclasses import dataclass

from python.activity_regime import ActivityRegimeClassifier
from python.liquidity_regime import LiquidityRegimeClassifier
from python.market_regime_config import (
    MARKET_REGIME_CONFIG_VERSION,
    MarketRegimeConfig,
)
from python.market_regime_contract import (
    MARKET_REGIME_CONTRACT_VERSION,
)
from python.regime_features import (
    REGIME_FEATURE_VERSION,
    RollingRegimeFeatureCalculator,
)
from python.regime_lookahead_guard import validate_feature_snapshots
from python.trend_regime import TrendRegimeClassifier
from python.volatility_regime import VolatilityRegimeClassifier

MARKET_REGIME_CLASSIFIER_VERSION = "market_regime_classifier_v1"


@dataclass(frozen=True)
class MarketRegimeSnapshot:
    timestamp: str
    address: str
    volatility: str
    trend: str
    liquidity: str
    activity: str
    composite_regime: str
    contract_version: str
    config_version: str
    feature_version: str
    classifier_version: str


class MarketRegimeClassifier:
    version = MARKET_REGIME_CLASSIFIER_VERSION

    def __init__(self, config=None):
        self.config = config or MarketRegimeConfig()
        self.features = RollingRegimeFeatureCalculator(self.config)
        self.volatility = VolatilityRegimeClassifier(self.config)
        self.trend = TrendRegimeClassifier(self.config)
        self.liquidity = LiquidityRegimeClassifier(self.config)
        self.activity = ActivityRegimeClassifier(self.config)

    def classify(self, rows):
        features = self.features.calculate(rows)
        validate_feature_snapshots(features)

        output = []

        for feature in features:
            volatility = self.volatility.classify(feature)
            trend = self.trend.classify(feature)
            liquidity = self.liquidity.classify(feature)
            activity = self.activity.classify(feature)

            composite = "|".join(
                (
                    volatility,
                    trend,
                    liquidity,
                    activity,
                )
            )

            output.append(
                MarketRegimeSnapshot(
                    timestamp=feature.timestamp,
                    address=feature.address,
                    volatility=volatility,
                    trend=trend,
                    liquidity=liquidity,
                    activity=activity,
                    composite_regime=composite,
                    contract_version=MARKET_REGIME_CONTRACT_VERSION,
                    config_version=MARKET_REGIME_CONFIG_VERSION,
                    feature_version=REGIME_FEATURE_VERSION,
                    classifier_version=self.version,
                )
            )

        return tuple(output)
