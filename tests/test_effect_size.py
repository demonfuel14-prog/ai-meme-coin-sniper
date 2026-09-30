from python.effect_size import (
    paired_effect_size,
)


def test_paired_effect_size():
    result = paired_effect_size(
        (1, 2, 3, 4),
        (2, 4, 4, 7),
    )

    assert result.sample_size == 4
    assert result.mean_difference == 1.75
    assert result.difference_stddev > 0


def test_zero_variance_difference_has_no_standardized_value():
    result = paired_effect_size(
        (1, 2, 3),
        (2, 3, 4),
    )

    assert result.mean_difference == 1.0
    assert result.standardized_mean_difference is None
