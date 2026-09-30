from types import SimpleNamespace
from python.liquidity_regime import LiquidityRegimeClassifier


def feature(history, value):
    return SimpleNamespace(
        history_count=history,
        avg_liquidity_usd=value,
    )


def test_liquidity_states():
    classifier = LiquidityRegimeClassifier()

    assert classifier.classify(feature(1, 100000)) == "INSUFFICIENT"
    assert classifier.classify(feature(3, 10000)) == "THIN"
    assert classifier.classify(feature(3, 40000)) == "NORMAL"
    assert classifier.classify(feature(3, 100000)) == "DEEP"
