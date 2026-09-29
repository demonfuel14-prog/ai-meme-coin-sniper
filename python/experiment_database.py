from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile
from typing import Any

from python.experiment_database_contract import (
    EXPERIMENT_DATABASE_CAN_EXECUTE_REAL_MONEY,
    EXPERIMENT_DATABASE_CAN_PROMOTE_CHAMPION,
    EXPERIMENT_DATABASE_CAN_ROLLBACK_CHAMPION,
    EXPERIMENT_DATABASE_CONTRACT_VERSION,
    EXPERIMENT_DATABASE_CONTROL_PLANE_AUTHORITY,
    EXPERIMENT_DATABASE_FILENAME,
    EXPERIMENT_DATABASE_MODE,
    EXPERIMENT_DATABASE_SCHEMA_SQL,
    EXPERIMENT_DATABASE_SCHEMA_VERSION,
    NORMALIZED_TABLES,
    SOURCE_HISTORIES_REMAIN_AUTHORITATIVE,
    validate_experiment_database_contract,
)
from python.storage_paths import data_path


EXPERIMENT_DATABASE_STORAGE_VERSION = (
    "experiment_database_storage_v1"
)

EXPERIMENT_DATABASE_PATH = data_path(
    EXPERIMENT_DATABASE_FILENAME
)

SQLITE_BUSY_TIMEOUT_MS = 5000


class ExperimentDatabaseError(RuntimeError):
    """Raised when Experiment Database storage is invalid or unsafe."""


def build_schema_fingerprint() -> str:
    return hashlib.sha256(
        EXPERIMENT_DATABASE_SCHEMA_SQL.encode(
            "utf-8"
        )
    ).hexdigest()


def expected_database_metadata() -> dict[str, str]:
    return {
        "contract_version": (
            EXPERIMENT_DATABASE_CONTRACT_VERSION
        ),
        "schema_version": str(
            EXPERIMENT_DATABASE_SCHEMA_VERSION
        ),
        "storage_version": (
            EXPERIMENT_DATABASE_STORAGE_VERSION
        ),
        "schema_sha256": (
            build_schema_fingerprint()
        ),
        "mode": EXPERIMENT_DATABASE_MODE,
        "source_histories_authoritative": "true",
        "control_plane_authority": "false",
        "can_promote_champion": "false",
        "can_rollback_champion": "false",
        "can_execute_real_money": "false",
    }


def _assert_storage_safety_contract() -> None:
    contract = (
        validate_experiment_database_contract()
    )

    if SOURCE_HISTORIES_REMAIN_AUTHORITATIVE is not True:
        raise ExperimentDatabaseError(
            "Source histories must remain authoritative."
        )

    if EXPERIMENT_DATABASE_CONTROL_PLANE_AUTHORITY is not False:
        raise ExperimentDatabaseError(
            "Experiment Database cannot have "
            "control-plane authority."
        )

    if EXPERIMENT_DATABASE_CAN_PROMOTE_CHAMPION is not False:
        raise ExperimentDatabaseError(
            "Experiment Database cannot promote Champion."
        )

    if EXPERIMENT_DATABASE_CAN_ROLLBACK_CHAMPION is not False:
        raise ExperimentDatabaseError(
            "Experiment Database cannot roll back Champion."
        )

    if EXPERIMENT_DATABASE_CAN_EXECUTE_REAL_MONEY is not False:
        raise ExperimentDatabaseError(
            "Experiment Database cannot execute "
            "real-money trades."
        )

    if (
        contract[
            "automatic_champion_promotion_allowed"
        ]
        is not False
    ):
        raise ExperimentDatabaseError(
            "Automatic Champion promotion must "
            "remain disabled."
        )

    if (
        contract["unattended_promotion_allowed"]
        is not False
    ):
        raise ExperimentDatabaseError(
            "Unattended promotion must remain disabled."
        )

    if (
        contract["real_money_execution_allowed"]
        is not False
    ):
        raise ExperimentDatabaseError(
            "Real-money execution must remain disabled."
        )

    if (
        contract["automatic_rollback_allowed"]
        is not False
    ):
        raise ExperimentDatabaseError(
            "Automatic rollback must remain disabled."
        )

    if (
        contract["rollback_requires_manual_approval"]
        is not True
    ):
        raise ExperimentDatabaseError(
            "Manual rollback approval must remain required."
        )


def _open_connection(
    path: Path,
    *,
    read_only: bool,
) -> sqlite3.Connection:
    path = Path(path)

    try:
        if read_only:
            if not path.exists():
                raise ExperimentDatabaseError(
                    "Experiment Database does not exist."
                )

            if not path.is_file():
                raise ExperimentDatabaseError(
                    "Experiment Database path is not a file."
                )

            uri = (
                path.resolve().as_uri()
                + "?mode=ro"
            )

            connection = sqlite3.connect(
                uri,
                uri=True,
            )

        else:
            connection = sqlite3.connect(
                str(path)
            )

        connection.row_factory = sqlite3.Row

        connection.execute(
            "PRAGMA foreign_keys = ON"
        )

        connection.execute(
            f"PRAGMA busy_timeout = "
            f"{SQLITE_BUSY_TIMEOUT_MS}"
        )

        if read_only:
            connection.execute(
                "PRAGMA query_only = ON"
            )

        foreign_keys = connection.execute(
            "PRAGMA foreign_keys"
        ).fetchone()

        if (
            foreign_keys is None
            or foreign_keys[0] != 1
        ):
            connection.close()

            raise ExperimentDatabaseError(
                "SQLite foreign-key enforcement "
                "could not be enabled."
            )

        return connection

    except ExperimentDatabaseError:
        raise

    except sqlite3.Error as exc:
        raise ExperimentDatabaseError(
            "Could not open Experiment Database."
        ) from exc


def _load_metadata(
    connection: sqlite3.Connection,
) -> dict[str, str]:
    try:
        rows = connection.execute(
            """
            SELECT metadata_key, metadata_value
            FROM experiment_database_metadata
            ORDER BY metadata_key
            """
        ).fetchall()

    except sqlite3.Error as exc:
        raise ExperimentDatabaseError(
            "Experiment Database metadata "
            "is missing or unreadable."
        ) from exc

    metadata = {
        str(row["metadata_key"]): str(
            row["metadata_value"]
        )
        for row in rows
    }

    return metadata


def _load_table_names(
    connection: sqlite3.Connection,
) -> set[str]:
    try:
        rows = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        ).fetchall()

    except sqlite3.Error as exc:
        raise ExperimentDatabaseError(
            "Experiment Database schema "
            "could not be inspected."
        ) from exc

    return {
        str(row["name"])
        for row in rows
    }


def _validate_connection(
    connection: sqlite3.Connection,
) -> dict[str, Any]:
    _assert_storage_safety_contract()

    try:
        integrity_rows = connection.execute(
            "PRAGMA integrity_check"
        ).fetchall()

    except sqlite3.Error as exc:
        raise ExperimentDatabaseError(
            "Experiment Database integrity "
            "check could not run."
        ) from exc

    integrity = [
        str(row[0])
        for row in integrity_rows
    ]

    if integrity != ["ok"]:
        raise ExperimentDatabaseError(
            "Experiment Database failed "
            "SQLite integrity validation."
        )

    try:
        foreign_key_errors = (
            connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()
        )

    except sqlite3.Error as exc:
        raise ExperimentDatabaseError(
            "Experiment Database foreign-key "
            "validation could not run."
        ) from exc

    if foreign_key_errors:
        raise ExperimentDatabaseError(
            "Experiment Database contains "
            "foreign-key violations."
        )

    expected_tables = set(
        NORMALIZED_TABLES
    )

    actual_tables = _load_table_names(
        connection
    )

    if actual_tables != expected_tables:
        raise ExperimentDatabaseError(
            "Experiment Database table set "
            "does not match schema v1."
        )

    metadata = _load_metadata(
        connection
    )

    expected_metadata = (
        expected_database_metadata()
    )

    if metadata != expected_metadata:
        raise ExperimentDatabaseError(
            "Experiment Database metadata "
            "does not match the Phase 6 contract."
        )

    try:
        user_version_row = connection.execute(
            "PRAGMA user_version"
        ).fetchone()

    except sqlite3.Error as exc:
        raise ExperimentDatabaseError(
            "Experiment Database schema version "
            "could not be read."
        ) from exc

    if user_version_row is None:
        raise ExperimentDatabaseError(
            "Experiment Database schema version "
            "is missing."
        )

    user_version = int(
        user_version_row[0]
    )

    if (
        user_version
        != EXPERIMENT_DATABASE_SCHEMA_VERSION
    ):
        raise ExperimentDatabaseError(
            "Experiment Database SQLite "
            "user_version is unsupported."
        )

    return {
        "storage_version": (
            EXPERIMENT_DATABASE_STORAGE_VERSION
        ),
        "contract_version": (
            EXPERIMENT_DATABASE_CONTRACT_VERSION
        ),
        "schema_version": (
            EXPERIMENT_DATABASE_SCHEMA_VERSION
        ),
        "schema_sha256": (
            build_schema_fingerprint()
        ),
        "mode": EXPERIMENT_DATABASE_MODE,
        "tables": tuple(
            sorted(actual_tables)
        ),
        "integrity_check": "ok",
        "foreign_key_violations": 0,
        "source_histories_authoritative": True,
        "control_plane_authority": False,
        "can_promote_champion": False,
        "can_rollback_champion": False,
        "can_execute_real_money": False,
    }


def validate_experiment_database(
    path: Path = EXPERIMENT_DATABASE_PATH,
) -> dict[str, Any]:
    path = Path(path)

    if not path.exists():
        raise ExperimentDatabaseError(
            "Experiment Database does not exist."
        )

    if not path.is_file():
        raise ExperimentDatabaseError(
            "Experiment Database path is not a file."
        )

    connection = None

    try:
        connection = _open_connection(
            path,
            read_only=True,
        )

        return _validate_connection(
            connection
        )

    except ExperimentDatabaseError:
        raise

    except sqlite3.Error as exc:
        raise ExperimentDatabaseError(
            "Experiment Database validation failed."
        ) from exc

    finally:
        if connection is not None:
            connection.close()


def open_experiment_database(
    path: Path = EXPERIMENT_DATABASE_PATH,
    *,
    read_only: bool = True,
) -> sqlite3.Connection:
    path = Path(path)

    validate_experiment_database(
        path
    )

    return _open_connection(
        path,
        read_only=read_only,
    )


def _create_database_at_path(
    path: Path,
) -> None:
    connection = None

    try:
        connection = _open_connection(
            path,
            read_only=False,
        )

        connection.execute(
            "PRAGMA synchronous = FULL"
        )

        connection.executescript(
            EXPERIMENT_DATABASE_SCHEMA_SQL
        )

        metadata = (
            expected_database_metadata()
        )

        connection.executemany(
            """
            INSERT INTO experiment_database_metadata (
                metadata_key,
                metadata_value
            )
            VALUES (?, ?)
            """,
            sorted(
                metadata.items()
            ),
        )

        connection.execute(
            "PRAGMA user_version = "
            + str(
                EXPERIMENT_DATABASE_SCHEMA_VERSION
            )
        )

        connection.commit()

    except sqlite3.Error as exc:
        if connection is not None:
            try:
                connection.rollback()
            except sqlite3.Error:
                pass

        raise ExperimentDatabaseError(
            "Could not initialize Experiment Database."
        ) from exc

    finally:
        if connection is not None:
            connection.close()


def initialize_experiment_database(
    path: Path = EXPERIMENT_DATABASE_PATH,
) -> dict[str, Any]:
    _assert_storage_safety_contract()

    path = Path(path)

    if path.exists():
        result = validate_experiment_database(
            path
        )

        return {
            **result,
            "created": False,
            "path": str(path),
        }

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    descriptor, temporary_name = (
        tempfile.mkstemp(
            prefix=(
                f".{path.name}."
            ),
            suffix=".tmp",
            dir=path.parent,
        )
    )

    os.close(descriptor)

    temporary_path = Path(
        temporary_name
    )

    try:
        _create_database_at_path(
            temporary_path
        )

        validate_experiment_database(
            temporary_path
        )

        with temporary_path.open(
            "r+b"
        ) as handle:
            os.fsync(
                handle.fileno()
            )

        if path.exists():
            raise ExperimentDatabaseError(
                "Experiment Database appeared "
                "during initialization; refusing "
                "to overwrite it."
            )

        os.replace(
            temporary_path,
            path,
        )

        result = validate_experiment_database(
            path
        )

        return {
            **result,
            "created": True,
            "path": str(path),
        }

    except Exception:
        if temporary_path.exists():
            try:
                temporary_path.unlink()
            except OSError:
                pass

        raise


def experiment_database_exists(
    path: Path = EXPERIMENT_DATABASE_PATH,
) -> bool:
    return Path(path).is_file()
