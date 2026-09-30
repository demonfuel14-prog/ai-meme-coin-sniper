from python.multiple_comparison import (
    benjamini_hochberg,
)


def test_bh_adjustment_is_deterministic():
    first = benjamini_hochberg(
        {
            "a": 0.01,
            "b": 0.04,
            "c": 0.20,
        }
    )

    second = benjamini_hochberg(
        {
            "c": 0.20,
            "b": 0.04,
            "a": 0.01,
        }
    )

    assert first == second


def test_adjusted_values_are_bounded():
    results = benjamini_hochberg(
        {
            "a": 0.001,
            "b": 0.5,
            "c": 1.0,
        }
    )

    assert all(
        0.0 <= item.adjusted_p_value <= 1.0
        for item in results
    )
