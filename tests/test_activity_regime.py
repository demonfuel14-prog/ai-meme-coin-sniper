from types import SimpleNamespace
from python.activity_regime import ActivityRegimeClassifier


def feature(history, volume, transactions):
    return SimpleNamespace(
        history_count=history,
        avg_volume_24h_usd=volume,
        avg_transactions_24h=transactions,
    )


def test_activity_states():
    classifier = ActivityRegimeClassifier()

    assert classifier.classify(feature(1, 1, 1)) == "INSUFFICIENT"
    assert classifier.classify(feature(3, 5000, 20)) == "QUIET"
    assert classifier.classify(feature(3, 50000, 200)) == "NORMAL"
    assert classifier.classify(feature(3, 200000, 200)) == "ELEVATED"
