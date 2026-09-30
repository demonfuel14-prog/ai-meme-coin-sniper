from python.stress_reconciliation import (
    reconcile_stress_evidence,
)


def test_reconciliation_classifies_without_repair():
    report = reconcile_stress_evidence(
        {
            "a": {
                "x": 1,
            },
            "b": {
                "x": 2,
            },
        },
        {
            "a": {
                "x": 1,
            },
            "b": {
                "x": 3,
            },
            "c": {},
        },
    )

    classifications = {
        item.key: item.classification
        for item in report.items
    }

    assert classifications == {
        "a": "MATCH",
        "b": "DRIFTED",
        "c": "EXTRA",
    }

    assert report.clean is False

    assert (
        report.automatic_repair_performed
        is False
    )
