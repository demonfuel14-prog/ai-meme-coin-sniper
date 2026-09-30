import json

import pytest

from python.paper_soak_batch import (
    build_paper_soak_batch,
)
from python.paper_soak_status import (
    inspect_paper_soak_evidence,
)
from python.paper_soak_storage import (
    load_paper_soak_batch,
    save_paper_soak_batch,
)


def make_batch():
    return build_paper_soak_batch(
        {
            "baseline": {
                "rows": 1000,
                "status": "HEALTHY",
            },
            "resume": {
                "rows": 1000,
                "status": "HEALTHY",
            },
        }
    )


def test_save_and_load(tmp_path):
    batch = make_batch()
    path = tmp_path / f"{batch.batch_id}.json"

    save_paper_soak_batch(path, batch)

    document = load_paper_soak_batch(path)

    assert document["batch"]["batch_id"] == batch.batch_id
    assert document["batch"]["fingerprint"] == batch.fingerprint


def test_identical_save_is_idempotent(tmp_path):
    batch = make_batch()
    path = tmp_path / f"{batch.batch_id}.json"

    save_paper_soak_batch(path, batch)
    before = path.read_bytes()

    save_paper_soak_batch(path, batch)

    assert path.read_bytes() == before


def test_different_existing_file_not_overwritten(tmp_path):
    batch = make_batch()
    path = tmp_path / f"{batch.batch_id}.json"

    path.write_text(
        "different\n",
        encoding="utf-8",
    )

    with pytest.raises(FileExistsError):
        save_paper_soak_batch(path, batch)


def test_tampering_is_detected(tmp_path):
    batch = make_batch()
    path = tmp_path / f"{batch.batch_id}.json"

    save_paper_soak_batch(path, batch)

    document = json.loads(
        path.read_text(encoding="utf-8")
    )

    document["batch"]["entries"][0][
        "evidence_fingerprint"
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
        load_paper_soak_batch(path)


def test_status_is_read_only(tmp_path):
    batch = make_batch()
    path = tmp_path / f"{batch.batch_id}.json"

    save_paper_soak_batch(path, batch)

    before = path.read_bytes()

    status = inspect_paper_soak_evidence(
        tmp_path
    )

    after = path.read_bytes()

    assert status.status == "HEALTHY"
    assert status.verified_files == 1
    assert status.invalid_files == 0
    assert status.read_only is True
    assert before == after


def test_status_reports_degraded(tmp_path):
    bad = tmp_path / "psb_bad.json"

    bad.write_text(
        "{}\n",
        encoding="utf-8",
    )

    status = inspect_paper_soak_evidence(
        tmp_path
    )

    assert status.status == "DEGRADED"
    assert status.invalid_files == 1


def test_status_reports_no_results(tmp_path):
    status = inspect_paper_soak_evidence(
        tmp_path
    )

    assert status.status == "NO_RESULTS"
    assert status.read_only is True
