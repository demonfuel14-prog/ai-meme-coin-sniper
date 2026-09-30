import json

import pytest

from python.statistical_batch import (
    build_statistical_batch,
)
from python.statistical_status import (
    inspect_statistical_evidence,
)
from python.statistical_storage import (
    load_statistical_evidence,
    save_statistical_evidence,
)


def make_batch():
    return build_statistical_batch(
        {
            "descriptive": {
                "mean": 10.0,
            },
            "confidence": {
                "lower": 8.0,
                "upper": 12.0,
            },
        }
    )


def test_storage_round_trip(tmp_path):
    batch = make_batch()

    path = (
        tmp_path
        / f"{batch.batch_id}.json"
    )

    save_statistical_evidence(
        path,
        batch,
    )

    document = load_statistical_evidence(
        path
    )

    assert (
        document["batch"]["batch_id"]
        == batch.batch_id
    )


def test_identical_save_is_idempotent(tmp_path):
    batch = make_batch()

    path = (
        tmp_path
        / f"{batch.batch_id}.json"
    )

    save_statistical_evidence(
        path,
        batch,
    )

    before = path.read_bytes()

    save_statistical_evidence(
        path,
        batch,
    )

    assert path.read_bytes() == before


def test_different_evidence_not_overwritten(tmp_path):
    batch = make_batch()

    path = (
        tmp_path
        / f"{batch.batch_id}.json"
    )

    path.write_text(
        "different\n",
        encoding="utf-8",
    )

    with pytest.raises(FileExistsError):
        save_statistical_evidence(
            path,
            batch,
        )


def test_tampering_is_detected(tmp_path):
    batch = make_batch()

    path = (
        tmp_path
        / f"{batch.batch_id}.json"
    )

    save_statistical_evidence(
        path,
        batch,
    )

    document = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    document["batch"][
        "entries"
    ][0][
        "fingerprint"
    ] = "tampered"

    path.write_text(
        json.dumps(
            document,
            sort_keys=True,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        load_statistical_evidence(
            path
        )


def test_status_is_read_only(tmp_path):
    batch = make_batch()

    path = (
        tmp_path
        / f"{batch.batch_id}.json"
    )

    save_statistical_evidence(
        path,
        batch,
    )

    before = path.read_bytes()

    status = inspect_statistical_evidence(
        tmp_path
    )

    after = path.read_bytes()

    assert status.status == "HEALTHY"
    assert status.read_only is True
    assert before == after


def test_status_detects_invalid_file(tmp_path):
    path = (
        tmp_path
        / "stb_bad.json"
    )

    path.write_text(
        "{}\n",
        encoding="utf-8",
    )

    status = inspect_statistical_evidence(
        tmp_path
    )

    assert status.status == "DEGRADED"
    assert status.invalid_files == 1
