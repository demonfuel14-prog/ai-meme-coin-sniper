from types import SimpleNamespace

from python.market_regime_config import MarketRegimeConfig
from python.volatility_regime import VolatilityRegimeClassifier


def feature(history, value):
    return SimpleNamespace(
        history_count=history,
        return_volatility_pct=value,
    )


def test_insufficient_history():
    classifier = VolatilityRegimeClassifier()
    assert classifier.classify(feature(1, 100)) == "INSUFFICIENT"


def test_low_normal_high():
    classifier = VolatilityRegimeClassifier(
        MarketRegimeConfig(minimum_history=3)
    )

    assert classifier.classify(feature(3, 1)) == "LOW"
    assert classifier.classify(feature(3, 4)) == "NORMAL"
    assert classifier.classify(feature(3, 10)) == "HIGH"
