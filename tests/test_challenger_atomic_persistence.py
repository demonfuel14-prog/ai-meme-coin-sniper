import json
from pathlib import Path

import pytest

from python import challenger_testing


def _temporary_files(path: Path):
    return list(
        path.parent.glob(
            f".{path.name}.*.tmp"
        )
    )


def test_atomic_save_writes_valid_json(
    tmp_path,
):
    path = (
        tmp_path
        / "nested"
        / "challenger_test_state.json"
    )

    data = {
        "status": "TESTING",
        "observations": 100,
        "nested": {
            "value": 1,
        },
    }

    challenger_testing._save_json(
        path,
        data,
    )

    assert path.exists()

    persisted = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    assert persisted == data

    assert (
        path.read_text(
            encoding="utf-8"
        ).endswith("\n")
    )

    assert _temporary_files(path) == []


def test_atomic_save_replaces_existing_json(
    tmp_path,
):
    path = (
        tmp_path
        / "challenger_test_state.json"
    )

    path.write_text(
        json.dumps(
            {
                "version": "old",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    challenger_testing._save_json(
        path,
        {
            "version": "new",
        },
    )

    persisted = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    assert persisted == {
        "version": "new",
    }

    assert _temporary_files(path) == []


def test_serialization_failure_preserves_existing_file(
    tmp_path,
):
    path = (
        tmp_path
        / "challenger_test_state.json"
    )

    original = (
        json.dumps(
            {
                "version": "safe",
            }
        )
        + "\n"
    )

    path.write_text(
        original,
        encoding="utf-8",
    )

    with pytest.raises(
        challenger_testing
        .ChallengerExperimentPersistenceError
    ):
        challenger_testing._save_json(
            path,
            {
                "invalid": float("nan"),
            },
        )

    assert (
        path.read_text(
            encoding="utf-8"
        )
        == original
    )

    assert _temporary_files(path) == []


def test_replace_failure_preserves_existing_file(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "challenger_test_state.json"
    )

    original = (
        json.dumps(
            {
                "version": "safe",
            }
        )
        + "\n"
    )

    path.write_text(
        original,
        encoding="utf-8",
    )

    def fail_replace(
        source,
        destination,
    ):
        raise OSError(
            "simulated replace failure"
        )

    monkeypatch.setattr(
        challenger_testing.os,
        "replace",
        fail_replace,
    )

    with pytest.raises(
        challenger_testing
        .ChallengerExperimentPersistenceError
    ):
        challenger_testing._save_json(
            path,
            {
                "version": "new",
            },
        )

    assert (
        path.read_text(
            encoding="utf-8"
        )
        == original
    )

    assert _temporary_files(path) == []


def test_atomic_temp_file_uses_destination_directory(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "state"
        / "challenger_test_state.json"
    )

    observed = {}

    original_replace = (
        challenger_testing.os.replace
    )

    def track_replace(
        source,
        destination,
    ):
        observed["source"] = Path(source)
        observed["destination"] = Path(
            destination
        )

        return original_replace(
            source,
            destination,
        )

    monkeypatch.setattr(
        challenger_testing.os,
        "replace",
        track_replace,
    )

    challenger_testing._save_json(
        path,
        {
            "status": "TESTING",
        },
    )

    assert (
        observed["source"].parent
        == path.parent
    )

    assert (
        observed["destination"]
        == path
    )

    assert (
        observed["source"].suffix
        == ".tmp"
    )

    assert _temporary_files(path) == []


def test_atomic_save_flushes_with_fsync(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "challenger_test_state.json"
    )

    calls = []

    original_fsync = (
        challenger_testing.os.fsync
    )

    def track_fsync(file_descriptor):
        calls.append(
            file_descriptor
        )

        return original_fsync(
            file_descriptor
        )

    monkeypatch.setattr(
        challenger_testing.os,
        "fsync",
        track_fsync,
    )

    challenger_testing._save_json(
        path,
        {
            "status": "TESTING",
        },
    )

    assert len(calls) == 1

    assert path.exists()
