import json
from pathlib import Path

import pytest

from python.production_paper_archive import (
    ARCHIVE_ENGINE_VERSION,
    ARCHIVE_MANIFEST_FILENAME,
    ARCHIVE_MANIFEST_HASH_FILENAME,
    COORDINATED_EPOCH_FILES,
    archive_production_epoch,
    build_paper_archive_evidence,
    sha256_file,
    validate_epoch_id,
    verify_epoch_archive,
)


def _make_data_dir(tmp_path: Path) -> Path:
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    for index, filename in enumerate(
        COORDINATED_EPOCH_FILES
    ):
        path = data_dir / filename

        if filename.endswith(".jsonl"):
            path.write_text(
                '{"event": 1}\n{"event": 2}\n',
                encoding="utf-8",
            )
        else:
            path.write_text(
                json.dumps({
                    "filename": filename,
                    "index": index,
                }),
                encoding="utf-8",
            )

    return data_dir


def test_archive_engine_version_is_frozen():
    assert (
        ARCHIVE_ENGINE_VERSION
        == "production_paper_archive_v1"
    )


def test_coordinated_file_set_contains_dashboard_evidence():
    assert COORDINATED_EPOCH_FILES == (
        "paper_trade_history.json",
        "simulated_execution_history.jsonl",
        "champion_challenger_history.json",
        "champion_challenger_shadow_history.json",
        "challenger_test_state.json",
        "strategy_proposal_history.json",
        "experiment_history.json",
        "daily_limit_state.json",
        "runtime_state.json",
        "scanner_state.json",
    )


def test_archive_refuses_running_writer(tmp_path):
    data_dir = _make_data_dir(tmp_path)

    with pytest.raises(
        RuntimeError,
        match="writer must be stopped",
    ):
        archive_production_epoch(
            data_dir=data_dir,
            epoch_id="production_paper_v1",
            writer_stopped=False,
        )


def test_archive_preserves_exact_bytes(tmp_path):
    data_dir = _make_data_dir(tmp_path)

    before = {
        filename: (
            data_dir / filename
        ).read_bytes()
        for filename in COORDINATED_EPOCH_FILES
    }

    archive_dir = archive_production_epoch(
        data_dir=data_dir,
        epoch_id="production_paper_v1",
        writer_stopped=True,
        code_revision="test-revision",
        archived_at="2026-09-30T04:00:00+00:00",
    )

    for filename in COORDINATED_EPOCH_FILES:
        assert (
            archive_dir / filename
        ).read_bytes() == before[filename]


def test_manifest_contains_every_required_file(tmp_path):
    data_dir = _make_data_dir(tmp_path)

    archive_dir = archive_production_epoch(
        data_dir=data_dir,
        epoch_id="production_paper_v1",
        writer_stopped=True,
    )

    manifest = verify_epoch_archive(
        archive_dir
    )

    assert (
        manifest["archive_engine_version"]
        == ARCHIVE_ENGINE_VERSION
    )

    assert (
        manifest["epoch_id"]
        == "production_paper_v1"
    )

    assert manifest["source_file_count"] == len(
        COORDINATED_EPOCH_FILES
    )

    assert tuple(
        entry["filename"]
        for entry in manifest["files"]
    ) == COORDINATED_EPOCH_FILES


def test_manifest_has_independent_sha256_sidecar(
    tmp_path,
):
    data_dir = _make_data_dir(tmp_path)

    archive_dir = archive_production_epoch(
        data_dir=data_dir,
        epoch_id="production_paper_v1",
        writer_stopped=True,
    )

    manifest_path = (
        archive_dir
        / ARCHIVE_MANIFEST_FILENAME
    )

    sidecar = (
        archive_dir
        / ARCHIVE_MANIFEST_HASH_FILENAME
    ).read_text(
        encoding="utf-8"
    ).strip()

    assert sidecar == sha256_file(
        manifest_path
    )


def test_archive_tampering_is_detected(tmp_path):
    data_dir = _make_data_dir(tmp_path)

    archive_dir = archive_production_epoch(
        data_dir=data_dir,
        epoch_id="production_paper_v1",
        writer_stopped=True,
    )

    target = (
        archive_dir
        / "paper_trade_history.json"
    )

    target.write_bytes(
        target.read_bytes() + b"TAMPER"
    )

    with pytest.raises(ValueError):
        verify_epoch_archive(
            archive_dir
        )


def test_manifest_tampering_is_detected(tmp_path):
    data_dir = _make_data_dir(tmp_path)

    archive_dir = archive_production_epoch(
        data_dir=data_dir,
        epoch_id="production_paper_v1",
        writer_stopped=True,
    )

    manifest_path = (
        archive_dir
        / ARCHIVE_MANIFEST_FILENAME
    )

    manifest_path.write_text(
        "{}\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        verify_epoch_archive(
            archive_dir
        )


def test_archive_refuses_overwrite(tmp_path):
    data_dir = _make_data_dir(tmp_path)

    archive_production_epoch(
        data_dir=data_dir,
        epoch_id="production_paper_v1",
        writer_stopped=True,
    )

    with pytest.raises(
        FileExistsError,
        match="Archive already exists",
    ):
        archive_production_epoch(
            data_dir=data_dir,
            epoch_id="production_paper_v1",
            writer_stopped=True,
        )


def test_missing_source_fails_before_archive(
    tmp_path,
):
    data_dir = _make_data_dir(tmp_path)

    (
        data_dir
        / "experiment_history.json"
    ).unlink()

    with pytest.raises(
        FileNotFoundError,
        match="experiment_history.json",
    ):
        archive_production_epoch(
            data_dir=data_dir,
            epoch_id="production_paper_v1",
            writer_stopped=True,
        )

    assert not (
        data_dir
        / "backups"
        / "production_paper_epochs"
        / "production_paper_v1"
    ).exists()


@pytest.mark.parametrize(
    "epoch_id",
    [
        "../escape",
        "a/b",
        "a\\b",
        "",
        ".hidden",
        "epoch id",
    ],
)
def test_unsafe_epoch_ids_are_rejected(
    epoch_id,
):
    with pytest.raises(ValueError):
        validate_epoch_id(epoch_id)


def test_step3_paper_archive_contract_integrates(
    tmp_path,
):
    data_dir = _make_data_dir(tmp_path)

    archive_dir = archive_production_epoch(
        data_dir=data_dir,
        epoch_id="production_paper_v1",
        writer_stopped=True,
    )

    evidence = build_paper_archive_evidence(
        archive_dir
    )

    assert (
        evidence.source_filename
        == "paper_trade_history.json"
    )

    assert (
        evidence.source_sha256
        == evidence.archive_sha256
    )

    assert (
        evidence.source_size_bytes
        == evidence.archive_size_bytes
    )

    assert evidence.archive_relative_path == (
        "backups/production_paper_epochs/"
        "production_paper_v1/"
        "paper_trade_history.json"
    )


def test_source_files_remain_unchanged(tmp_path):
    data_dir = _make_data_dir(tmp_path)

    before = {
        filename: sha256_file(
            data_dir / filename
        )
        for filename in COORDINATED_EPOCH_FILES
    }

    archive_production_epoch(
        data_dir=data_dir,
        epoch_id="production_paper_v1",
        writer_stopped=True,
    )

    after = {
        filename: sha256_file(
            data_dir / filename
        )
        for filename in COORDINATED_EPOCH_FILES
    }

    assert after == before
