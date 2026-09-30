from types import SimpleNamespace
from python.trend_regime import TrendRegimeClassifier


def feature(history, value):
    return SimpleNamespace(
        history_count=history,
        trend_return_pct=value,
    )


def test_trend_states():
    classifier = TrendRegimeClassifier()

    assert classifier.classify(feature(1, 50)) == "INSUFFICIENT"
    assert classifier.classify(feature(3, -10)) == "BEARISH"
    assert classifier.classify(feature(3, 0)) == "SIDEWAYS"
    assert classifier.classify(feature(3, 10)) == "BULLISH"
