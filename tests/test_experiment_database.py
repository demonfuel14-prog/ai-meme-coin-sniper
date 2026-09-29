from __future__ import annotations

import hashlib
from pathlib import Path
import sqlite3

import pytest

from python.experiment_database import (
    EXPERIMENT_DATABASE_STORAGE_VERSION,
    ExperimentDatabaseError,
    build_schema_fingerprint,
    expected_database_metadata,
    experiment_database_exists,
    initialize_experiment_database,
    open_experiment_database,
    validate_experiment_database,
)
from python.experiment_database_contract import (
    EXPERIMENT_DATABASE_CONTRACT_VERSION,
    EXPERIMENT_DATABASE_MODE,
    EXPERIMENT_DATABASE_SCHEMA_SQL,
    EXPERIMENT_DATABASE_SCHEMA_VERSION,
    NORMALIZED_TABLES,
)


def database_path(
    tmp_path: Path,
) -> Path:
    return (
        tmp_path
        / "nested"
        / "experiment_database.sqlite3"
    )


def test_schema_fingerprint_is_deterministic():
    expected = hashlib.sha256(
        EXPERIMENT_DATABASE_SCHEMA_SQL.encode(
            "utf-8"
        )
    ).hexdigest()

    assert build_schema_fingerprint() == expected
    assert len(expected) == 64


def test_expected_metadata_is_versioned_and_safe():
    metadata = expected_database_metadata()

    assert metadata["contract_version"] == (
        EXPERIMENT_DATABASE_CONTRACT_VERSION
    )

    assert metadata["schema_version"] == str(
        EXPERIMENT_DATABASE_SCHEMA_VERSION
    )

    assert metadata["storage_version"] == (
        EXPERIMENT_DATABASE_STORAGE_VERSION
    )

    assert metadata["mode"] == (
        EXPERIMENT_DATABASE_MODE
    )

    assert (
        metadata[
            "source_histories_authoritative"
        ]
        == "true"
    )

    assert (
        metadata["control_plane_authority"]
        == "false"
    )

    assert (
        metadata["can_promote_champion"]
        == "false"
    )

    assert (
        metadata["can_rollback_champion"]
        == "false"
    )

    assert (
        metadata["can_execute_real_money"]
        == "false"
    )


def test_initialize_creates_parent_and_database(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    assert not path.exists()

    result = initialize_experiment_database(
        path
    )

    assert path.is_file()
    assert result["created"] is True
    assert result["integrity_check"] == "ok"
    assert result["schema_version"] == 1
    assert result["control_plane_authority"] is False
    assert result["can_promote_champion"] is False
    assert result["can_rollback_champion"] is False
    assert result["can_execute_real_money"] is False


def test_initialize_is_idempotent_for_valid_database(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    first = initialize_experiment_database(
        path
    )

    before = path.read_bytes()

    second = initialize_experiment_database(
        path
    )

    after = path.read_bytes()

    assert first["created"] is True
    assert second["created"] is False
    assert before == after


def test_validate_returns_expected_tables(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    initialize_experiment_database(
        path
    )

    result = validate_experiment_database(
        path
    )

    assert set(result["tables"]) == set(
        NORMALIZED_TABLES
    )

    assert (
        result["foreign_key_violations"]
        == 0
    )


def test_database_metadata_is_persisted_exactly(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    initialize_experiment_database(
        path
    )

    connection = sqlite3.connect(
        str(path)
    )

    try:
        rows = connection.execute(
            """
            SELECT metadata_key, metadata_value
            FROM experiment_database_metadata
            ORDER BY metadata_key
            """
        ).fetchall()

    finally:
        connection.close()

    assert dict(rows) == (
        expected_database_metadata()
    )


def test_sqlite_user_version_matches_contract(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    initialize_experiment_database(
        path
    )

    connection = sqlite3.connect(
        str(path)
    )

    try:
        row = connection.execute(
            "PRAGMA user_version"
        ).fetchone()

    finally:
        connection.close()

    assert row == (
        EXPERIMENT_DATABASE_SCHEMA_VERSION,
    )


def test_open_read_only_database_rejects_writes(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    initialize_experiment_database(
        path
    )

    connection = open_experiment_database(
        path,
        read_only=True,
    )

    try:
        with pytest.raises(
            sqlite3.OperationalError
        ):
            connection.execute(
                """
                INSERT INTO experiment_database_metadata (
                    metadata_key,
                    metadata_value
                )
                VALUES ('forbidden', 'write')
                """
            )

    finally:
        connection.close()


def test_write_connection_still_enforces_foreign_keys(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    initialize_experiment_database(
        path
    )

    connection = open_experiment_database(
        path,
        read_only=False,
    )

    try:
        row = connection.execute(
            "PRAGMA foreign_keys"
        ).fetchone()

        assert row[0] == 1

    finally:
        connection.close()


def test_missing_database_fails_closed(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    with pytest.raises(
        ExperimentDatabaseError
    ):
        validate_experiment_database(
            path
        )


def test_corrupt_database_fails_closed(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    path.parent.mkdir(
        parents=True
    )

    path.write_bytes(
        b"not-a-sqlite-database"
    )

    with pytest.raises(
        ExperimentDatabaseError
    ):
        validate_experiment_database(
            path
        )


def test_wrong_metadata_fails_closed(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    initialize_experiment_database(
        path
    )

    connection = sqlite3.connect(
        str(path)
    )

    try:
        connection.execute(
            """
            UPDATE experiment_database_metadata
            SET metadata_value = ?
            WHERE metadata_key = ?
            """,
            (
                "unsafe",
                "mode",
            ),
        )

        connection.commit()

    finally:
        connection.close()

    with pytest.raises(
        ExperimentDatabaseError
    ):
        validate_experiment_database(
            path
        )


def test_wrong_user_version_fails_closed(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    initialize_experiment_database(
        path
    )

    connection = sqlite3.connect(
        str(path)
    )

    try:
        connection.execute(
            "PRAGMA user_version = 999"
        )

        connection.commit()

    finally:
        connection.close()

    with pytest.raises(
        ExperimentDatabaseError
    ):
        validate_experiment_database(
            path
        )


def test_extra_table_fails_closed(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    initialize_experiment_database(
        path
    )

    connection = sqlite3.connect(
        str(path)
    )

    try:
        connection.execute(
            """
            CREATE TABLE unexpected_table (
                value TEXT
            )
            """
        )

        connection.commit()

    finally:
        connection.close()

    with pytest.raises(
        ExperimentDatabaseError
    ):
        validate_experiment_database(
            path
        )


def test_existing_invalid_database_is_not_overwritten(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    path.parent.mkdir(
        parents=True
    )

    original = (
        b"existing-invalid-database"
    )

    path.write_bytes(
        original
    )

    with pytest.raises(
        ExperimentDatabaseError
    ):
        initialize_experiment_database(
            path
        )

    assert path.read_bytes() == original


def test_experiment_database_exists_reports_file_state(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    assert (
        experiment_database_exists(path)
        is False
    )

    initialize_experiment_database(
        path
    )

    assert (
        experiment_database_exists(path)
        is True
    )


def test_new_database_starts_empty(
    tmp_path,
):
    path = database_path(
        tmp_path
    )

    initialize_experiment_database(
        path
    )

    connection = open_experiment_database(
        path,
        read_only=True,
    )

    try:
        assert connection.execute(
            "SELECT COUNT(*) FROM source_records"
        ).fetchone()[0] == 0

        assert connection.execute(
            "SELECT COUNT(*) FROM experiment_records"
        ).fetchone()[0] == 0

        assert connection.execute(
            "SELECT COUNT(*) FROM proposal_records"
        ).fetchone()[0] == 0

    finally:
        connection.close()
