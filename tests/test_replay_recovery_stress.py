import pytest

from python.replay_recovery_stress import (
    create_checkpoint,
    resume_events,
)


def test_replay_resume_detects_prefix_drift():
    events = (
        {"x": 1},
        {"x": 2},
        {"x": 3},
    )

    checkpoint = create_checkpoint(
        events,
        2,
    )

    assert resume_events(
        events,
        checkpoint,
    ) == (
        {"x": 3},
    )

    with pytest.raises(ValueError):
        resume_events(
            (
                {"x": 9},
                {"x": 2},
                {"x": 3},
            ),
            checkpoint,
        )
