import math

from python.descriptive_statistics import (
    describe_sample,
)


def test_descriptive_statistics():
    result = describe_sample(
        (1, 2, 3, 4, 5)
    )

    assert result.count == 5
    assert result.mean == 3.0
    assert result.median == 3.0
    assert math.isclose(
        result.sample_stddev,
        1.5811388300841898,
    )
    assert result.minimum == 1.0
    assert result.maximum == 5.0


def test_single_observation_has_zero_stddev():
    result = describe_sample((5,))

    assert result.sample_stddev == 0.0
