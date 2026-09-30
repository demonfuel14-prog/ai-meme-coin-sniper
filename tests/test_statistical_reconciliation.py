from python.statistical_reconciliation import (
    reconcile_statistical_evidence,
)


def test_reconciliation_classifies_evidence():
    report = reconcile_statistical_evidence(
        {
            "match": {"x": 1},
            "missing": {"x": 2},
            "drift": {"x": 3},
        },
        {
            "match": {"x": 1},
            "drift": {"x": 4},
            "extra": {"x": 5},
        },
    )

    assert report.matches == 1
    assert report.missing == 1
    assert report.extra == 1
    assert report.drifted == 1
    assert report.automatic_repair_performed is False
