import pytest

from python.long_duration_paper_config import (
    LONG_DURATION_PAPER_CONFIG_VERSION,
    LongDurationPaperConfig,
)


def test_config_version_is_stable():
    assert (
        LONG_DURATION_PAPER_CONFIG_VERSION
        == "long_duration_paper_config_v1"
    )


def test_default_soak_config_is_valid():
    config = LongDurationPaperConfig()

    assert config.window_size == 250
    assert config.cycles == 10
    assert config.checkpoint_every_windows == 5
    assert config.max_consecutive_failures == 3
    assert config.max_total_failures == 10
    assert config.evidence_buffer_size == 1000


@pytest.mark.parametrize(
    "field",
    (
        "window_size",
        "cycles",
        "checkpoint_every_windows",
        "max_consecutive_failures",
        "max_total_failures",
        "evidence_buffer_size",
    ),
)
def test_non_positive_values_fail_closed(field):
    values = {
        "window_size": 250,
        "cycles": 10,
        "checkpoint_every_windows": 5,
        "max_consecutive_failures": 3,
        "max_total_failures": 10,
        "evidence_buffer_size": 1000,
    }

    values[field] = 0

    with pytest.raises(ValueError):
        LongDurationPaperConfig(**values)


def test_consecutive_limit_cannot_exceed_total_limit():
    with pytest.raises(ValueError):
        LongDurationPaperConfig(
            max_consecutive_failures=11,
            max_total_failures=10,
        )
