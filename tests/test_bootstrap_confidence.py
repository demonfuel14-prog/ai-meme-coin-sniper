from python.bootstrap_confidence import (
    bootstrap_mean_confidence_interval,
)


def test_bootstrap_is_deterministic():
    values = tuple(range(1, 51))

    first = bootstrap_mean_confidence_interval(
        values,
        iterations=500,
        seed=123,
    )

    second = bootstrap_mean_confidence_interval(
        values,
        iterations=500,
        seed=123,
    )

    assert first == second


def test_interval_contains_sample_mean_for_simple_data():
    result = bootstrap_mean_confidence_interval(
        tuple(range(1, 101)),
        iterations=500,
        seed=1,
    )

    assert result.lower <= result.estimate
    assert result.estimate <= result.upper
