from python.distribution_statistics import (
    distribution_statistics,
)


def test_distribution_statistics():
    result = distribution_statistics(
        (-10, -5, 0, 5, 10)
    )

    assert result.count == 5
    assert result.p50 == 0.0
    assert result.downside_frequency == 0.4
    assert result.minimum == -10.0
    assert result.maximum == 10.0
