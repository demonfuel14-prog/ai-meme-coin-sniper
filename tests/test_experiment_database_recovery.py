from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

import python.experiment_database_recovery as recovery
from python.experiment_database import (
    initialize_experiment_database,
    validate_experiment_database,
)


def source_dir(
    tmp_path: Path,
) -> Path:
    root = (
        tmp_path
        / "sources"
    )

    root.mkdir()

    (
        root
        / "experiment_history.json"
    ).write_text(
        "[]\n",
        encoding="utf-8",
    )

    return root


def corrupt_database(
    path: Path,
) -> None:
    initialize_experiment_database(
        path
    )

    raw = bytearray(
        path.read_bytes()
    )

    raw[:16] = (
        b"NOT_A_SQLITE_DB!"
    )

    path.write_bytes(
        raw
    )


def fake_rebuild(
    *,
    candidate_path: Path,
    source_data_dir: Path,
):
    assert source_data_dir.is_dir()

    initialize_experiment_database(
        candidate_path
    )

    return {
        "database_path":
            str(candidate_path)
    }


def test_manifest_is_deterministic_and_hash_bound(
    tmp_path,
):
    sources = source_dir(
        tmp_path
    )

    first = (
        recovery
        .build_authoritative_source_manifest(
            sources
        )
    )

    second = (
        recovery
        .build_authoritative_source_manifest(
            sources
        )
    )

    assert first == second
    assert first["source_count"] == 1

    assert (
        first["sources"][0][
            "source_locator"
        ]
        == "experiment_history.json"
    )

    assert (
        len(first["fingerprint"])
        == 64
    )

    (
        sources
        / "experiment_history.json"
    ).write_text(
        "[ ]\n",
        encoding="utf-8",
    )

    changed = (
        recovery
        .build_authoritative_source_manifest(
            sources
        )
    )

    assert (
        changed["fingerprint"]
        != first["fingerprint"]
    )


def test_health_reports_missing_healthy_and_invalid(
    tmp_path,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    assert (
        recovery
        .inspect_experiment_database_health(
            database
        )["health"]
        == "MISSING"
    )

    initialize_experiment_database(
        database
    )

    assert (
        recovery
        .inspect_experiment_database_health(
            database
        )["health"]
        == "HEALTHY"
    )

    raw = bytearray(
        database.read_bytes()
    )

    raw[:16] = (
        b"NOT_A_SQLITE_DB!"
    )

    database.write_bytes(
        raw
    )

    assert (
        recovery
        .inspect_experiment_database_health(
            database
        )["health"]
        == "INVALID"
    )


def test_healthy_database_is_noop(
    tmp_path,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    initialize_experiment_database(
        database
    )

    before = database.read_bytes()

    sources = source_dir(
        tmp_path
    )

    result = (
        recovery
        .recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )
    )

    assert (
        result["status"]
        == "HEALTHY"
    )

    assert (
        result["recovery_performed"]
        is False
    )

    assert (
        database.read_bytes()
        == before
    )

    assert not (
        recovery
        .build_recovery_state_path(
            database
        )
        .exists()
    )


def test_corrupt_database_is_rebuilt_and_journal_completed(
    tmp_path,
    monkeypatch,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    corrupt_database(
        database
    )

    sources = source_dir(
        tmp_path
    )

    monkeypatch.setattr(
        recovery,
        "_rebuild_candidate",
        fake_rebuild,
    )

    result = (
        recovery
        .recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )
    )

    assert (
        result["status"]
        == recovery.RECOVERY_COMPLETED
    )

    assert (
        result["recovery_performed"]
        is True
    )

    validate_experiment_database(
        database
    )

    state = (
        recovery
        .load_experiment_database_recovery_state(
            recovery
            .build_recovery_state_path(
                database
            )
        )
    )

    assert state is not None

    assert (
        state["status"]
        == recovery.RECOVERY_COMPLETED
    )

    assert (
        state[
            "installed_database_sha256"
        ]
        == result["database_sha256"]
    )

    assert not (
        recovery
        .build_recovery_candidate_path(
            database
        )
        .exists()
    )


def test_missing_database_is_rebuilt(
    tmp_path,
    monkeypatch,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    sources = source_dir(
        tmp_path
    )

    monkeypatch.setattr(
        recovery,
        "_rebuild_candidate",
        fake_rebuild,
    )

    result = (
        recovery
        .recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )
    )

    assert (
        result["status"]
        == recovery.RECOVERY_COMPLETED
    )

    assert (
        result["recovery_performed"]
        is True
    )

    validate_experiment_database(
        database
    )


def test_completed_recovery_restart_is_idempotent(
    tmp_path,
    monkeypatch,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    corrupt_database(
        database
    )

    sources = source_dir(
        tmp_path
    )

    monkeypatch.setattr(
        recovery,
        "_rebuild_candidate",
        fake_rebuild,
    )

    first = (
        recovery
        .recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )
    )

    before = database.read_bytes()

    second = (
        recovery
        .recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )
    )

    assert (
        second["status"]
        == recovery.RECOVERY_COMPLETED
    )

    assert (
        second["recovery_id"]
        == first["recovery_id"]
    )

    assert (
        second["recovery_performed"]
        is False
    )

    assert (
        database.read_bytes()
        == before
    )


def test_source_change_during_prepared_recovery_fails_closed(
    tmp_path,
    monkeypatch,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    corrupt_database(
        database
    )

    sources = source_dir(
        tmp_path
    )

    def fail_rebuild(**kwargs):
        raise (
            recovery
            .ExperimentDatabaseRecoveryError(
                "simulated crash"
            )
        )

    monkeypatch.setattr(
        recovery,
        "_rebuild_candidate",
        fail_rebuild,
    )

    with pytest.raises(
        recovery.ExperimentDatabaseRecoveryError,
        match="simulated crash",
    ):
        recovery.recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )

    state_path = (
        recovery
        .build_recovery_state_path(
            database
        )
    )

    state = (
        recovery
        .load_experiment_database_recovery_state(
            state_path
        )
    )

    assert state is not None

    assert (
        state["status"]
        == recovery.RECOVERY_PREPARED
    )

    (
        sources
        / "experiment_history.json"
    ).write_text(
        "[ ]\n",
        encoding="utf-8",
    )

    with pytest.raises(
        recovery.ExperimentDatabaseRecoveryError,
        match=(
            "authoritative source histories changed"
        ),
    ):
        recovery.recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )


def test_valid_candidate_is_adopted_after_prepared_restart(
    tmp_path,
    monkeypatch,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    corrupt_database(
        database
    )

    sources = source_dir(
        tmp_path
    )

    state_path = (
        recovery
        .build_recovery_state_path(
            database
        )
    )

    candidate = (
        recovery
        .build_recovery_candidate_path(
            database
        )
    )

    manifest = (
        recovery
        .build_authoritative_source_manifest(
            sources
        )
    )

    health = (
        recovery
        .inspect_experiment_database_health(
            database
        )
    )

    state = recovery._new_state(
        database_path=database,
        candidate_path=candidate,
        manifest=manifest,
        health=health,
    )

    recovery._atomic_write_json(
        state_path,
        state,
    )

    initialize_experiment_database(
        candidate
    )

    def must_not_rebuild(**kwargs):
        raise AssertionError(
            "valid restart candidate should be adopted"
        )

    monkeypatch.setattr(
        recovery,
        "_rebuild_candidate",
        must_not_rebuild,
    )

    result = (
        recovery
        .recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
            recovery_path=state_path,
        )
    )

    assert (
        result["status"]
        == recovery.RECOVERY_COMPLETED
    )

    validate_experiment_database(
        database
    )

    assert not candidate.exists()


def test_installing_restart_completes_after_replace(
    tmp_path,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    corrupt_database(
        database
    )

    sources = source_dir(
        tmp_path
    )

    state_path = (
        recovery
        .build_recovery_state_path(
            database
        )
    )

    candidate = (
        recovery
        .build_recovery_candidate_path(
            database
        )
    )

    manifest = (
        recovery
        .build_authoritative_source_manifest(
            sources
        )
    )

    health = (
        recovery
        .inspect_experiment_database_health(
            database
        )
    )

    state = recovery._new_state(
        database_path=database,
        candidate_path=candidate,
        manifest=manifest,
        health=health,
    )

    recovery._atomic_write_json(
        state_path,
        state,
    )

    initialize_experiment_database(
        candidate
    )

    candidate_hash = (
        recovery
        ._sha256_file(
            candidate
        )
    )

    state = recovery._write_state(
        state_path,
        state,
        status=recovery.RECOVERY_REBUILT,
        candidate_sha256=candidate_hash,
    )

    state = recovery._write_state(
        state_path,
        state,
        status=recovery.RECOVERY_INSTALLING,
        candidate_sha256=candidate_hash,
    )

    os.replace(
        candidate,
        database,
    )

    result = (
        recovery
        .recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
            recovery_path=state_path,
        )
    )

    assert (
        result["status"]
        == recovery.RECOVERY_COMPLETED
    )

    assert (
        result["recovery_performed"]
        is False
    )

    assert (
        result["database_sha256"]
        == candidate_hash
    )


def test_orphaned_candidate_fails_closed(
    tmp_path,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    corrupt_database(
        database
    )

    sources = source_dir(
        tmp_path
    )

    candidate = (
        recovery
        .build_recovery_candidate_path(
            database
        )
    )

    initialize_experiment_database(
        candidate
    )

    with pytest.raises(
        recovery.ExperimentDatabaseRecoveryError,
        match="orphaned recovery candidate",
    ):
        recovery.recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )


def test_unexpected_healthy_target_before_installing_fails_closed(
    tmp_path,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    corrupt_database(
        database
    )

    sources = source_dir(
        tmp_path
    )

    state_path = (
        recovery
        .build_recovery_state_path(
            database
        )
    )

    candidate = (
        recovery
        .build_recovery_candidate_path(
            database
        )
    )

    manifest = (
        recovery
        .build_authoritative_source_manifest(
            sources
        )
    )

    health = (
        recovery
        .inspect_experiment_database_health(
            database
        )
    )

    state = recovery._new_state(
        database_path=database,
        candidate_path=candidate,
        manifest=manifest,
        health=health,
    )

    recovery._atomic_write_json(
        state_path,
        state,
    )

    database.unlink()

    initialize_experiment_database(
        database
    )

    with pytest.raises(
        recovery.ExperimentDatabaseRecoveryError,
        match="database target changed",
    ):
        recovery.recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
            recovery_path=state_path,
        )


def test_later_corruption_starts_new_recovery_cycle(
    tmp_path,
    monkeypatch,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    corrupt_database(
        database
    )

    sources = source_dir(
        tmp_path
    )

    monkeypatch.setattr(
        recovery,
        "_rebuild_candidate",
        fake_rebuild,
    )

    first = (
        recovery
        .recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )
    )

    raw = bytearray(
        database.read_bytes()
    )

    raw[:16] = (
        b"SECOND_CORRUPT!!"
    )

    database.write_bytes(
        raw
    )

    second = (
        recovery
        .recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )
    )

    assert (
        second["status"]
        == recovery.RECOVERY_COMPLETED
    )

    assert (
        second["recovery_performed"]
        is True
    )

    assert (
        second["recovery_id"]
        != first["recovery_id"]
    )

    validate_experiment_database(
        database
    )


def test_completed_journal_rejects_unexpected_valid_target(
    tmp_path,
    monkeypatch,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    corrupt_database(
        database
    )

    sources = source_dir(
        tmp_path
    )

    monkeypatch.setattr(
        recovery,
        "_rebuild_candidate",
        fake_rebuild,
    )

    recovery.recover_experiment_database(
        database_path=database,
        source_data_dir=sources,
    )

    database.unlink()

    initialize_experiment_database(
        database
    )

    connection = sqlite3.connect(
        database
    )

    try:
        connection.execute(
            "PRAGMA application_id = 12345"
        )
        connection.commit()

    finally:
        connection.close()

    validate_experiment_database(
        database
    )

    with pytest.raises(
        recovery.ExperimentDatabaseRecoveryError,
        match=(
            "does not match completed recovery journal"
        ),
    ):
        recovery.recover_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )


def test_recovery_module_has_no_control_authority():
    assert (
        recovery.DATABASE_CONTROL_AUTHORITY
        is False
    )

    assert (
        recovery
        .AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        is False
    )

    assert (
        recovery
        .UNATTENDED_PROMOTION_ALLOWED
        is False
    )

    assert (
        recovery
        .AUTOMATIC_ROLLBACK_ALLOWED
        is False
    )

    assert (
        recovery
        .REAL_MONEY_EXECUTION_ALLOWED
        is False
    )