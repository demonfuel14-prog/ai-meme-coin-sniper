from dataclasses import FrozenInstanceError

import pytest

from python.long_duration_paper_models import (
    PaperSoakWindow,
)


def test_soak_window_fields():
    window = PaperSoakWindow(
        index=0,
        cycle=0,
        start=0,
        end=250,
    )

    assert window.index == 0
    assert window.cycle == 0
    assert window.start == 0
    assert window.end == 250


def test_soak_window_is_immutable():
    window = PaperSoakWindow(
        index=0,
        cycle=0,
        start=0,
        end=250,
    )

    with pytest.raises(FrozenInstanceError):
        window.end = 500
