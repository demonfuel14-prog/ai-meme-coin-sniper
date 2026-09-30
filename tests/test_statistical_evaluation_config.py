import pytest

from python.statistical_evaluation_config import (
    StatisticalEvaluationConfig,
)


def test_default_config_is_valid():
    config = StatisticalEvaluationConfig()

    assert config.minimum_sample_size == 30
    assert config.bootstrap_iterations == 2000
    assert config.confidence_level == 0.95
    assert config.bootstrap_seed == 14001


def test_invalid_sample_size_fails():
    with pytest.raises(ValueError):
        StatisticalEvaluationConfig(
            minimum_sample_size=1
        )


def test_invalid_bootstrap_iterations_fail():
    with pytest.raises(ValueError):
        StatisticalEvaluationConfig(
            bootstrap_iterations=99
        )


def test_invalid_confidence_fails():
    with pytest.raises(ValueError):
        StatisticalEvaluationConfig(
            confidence_level=1.0
        )


def test_invalid_trim_fraction_fails():
    with pytest.raises(ValueError):
        StatisticalEvaluationConfig(
            trim_fraction=0.5
        )
