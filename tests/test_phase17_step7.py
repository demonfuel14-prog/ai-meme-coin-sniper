from pathlib import Path

import pytest

from python.phase17_security import contained_path


def test_production_state_paths_must_remain_inside_data_dir(tmp_path):
    data = tmp_path / "data"
    data.mkdir()

    good = contained_path(
        data,
        "state.json",
    )

    assert good == (
        data / "state.json"
    ).resolve()

    with pytest.raises(ValueError):
        contained_path(
            data,
            Path("..") / "escape.json",
        )