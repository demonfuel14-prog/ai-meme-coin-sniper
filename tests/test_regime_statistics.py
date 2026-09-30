from python.regime_statistics import (
    stratify_statistics_by_regime,
)


def test_regime_statistics_are_sorted():
    results = stratify_statistics_by_regime(
        {
            "volatile": (1, 2, 3),
            "calm": (4, 5, 6),
        }
    )

    assert [
        result.regime
        for result in results
    ] == [
        "calm",
        "volatile",
    ]

    assert results[0].statistics.mean == 5.0
    assert results[1].statistics.mean == 2.0
