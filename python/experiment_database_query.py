from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from python.experiment_database import (
    EXPERIMENT_DATABASE_PATH,
    open_experiment_database,
    validate_experiment_database,
)
from python.experiment_database_fingerprints import (
    verify_experiment_record_integrity,
)

EXPERIMENT_DATABASE_QUERY_VERSION = "experiment_database_query_v1"
DEFAULT_QUERY_LIMIT = 100
MAX_QUERY_LIMIT = 500


class ExperimentDatabaseQueryError(RuntimeError):
    """Raised when a read-only Experiment Database query is invalid."""


def _optional_text(value: Any, field_name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ExperimentDatabaseQueryError(f"{field_name} must be a string.")
    normalized = value.strip()
    if not normalized:
        raise ExperimentDatabaseQueryError(f"{field_name} cannot be empty.")
    return normalized


def _require_limit(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ExperimentDatabaseQueryError("limit must be an integer.")
    if value < 1 or value > MAX_QUERY_LIMIT:
        raise ExperimentDatabaseQueryError(
            f"limit must be between 1 and {MAX_QUERY_LIMIT}."
        )
    return value


def _json_value(value: str | None, field_name: str) -> Any:
    if value is None:
        return None
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ExperimentDatabaseQueryError(
            f"Stored {field_name} is not valid JSON."
        ) from exc


def _row_to_record(row: Any) -> dict[str, Any]:
    return {
        "record_id": row["record_id"],
        "source_record_id": row["source_record_id"],
        "source_kind": row["source_kind"],
        "source_locator": row["source_locator"],
        "source_record_key": row["source_record_key"],
        "source_hash": row["source_hash"],
        "source_imported_at": row["source_imported_at"],
        "test_id": row["test_id"],
        "proposal_id": row["proposal_id"],
        "champion_version": row["champion_version"],
        "challenger_version": row["challenger_version"],
        "lifecycle_status": row["lifecycle_status"],
        "decision": row["decision"],
        "started_at": row["started_at"],
        "completed_at": row["completed_at"],
        "champion_parameters": _json_value(
            row["champion_parameters_json"],
            "champion_parameters_json",
        ),
        "challenger_parameters": _json_value(
            row["challenger_parameters_json"],
            "challenger_parameters_json",
        ),
        "execution_model": _json_value(
            row["execution_model_json"],
            "execution_model_json",
        ),
        "metrics": _json_value(
            row["metrics_json"],
            "metrics_json",
        ),
        "experiment_payload": _json_value(
            row["experiment_payload_json"],
            "experiment_payload_json",
        ),
        "source_payload": _json_value(
            row["source_payload_json"],
            "source_payload_json",
        ),
    }


_SELECT = """
SELECT
    e.record_id,
    e.source_record_id,
    e.test_id,
    e.proposal_id,
    e.champion_version,
    e.challenger_version,
    e.lifecycle_status,
    e.decision,
    e.started_at,
    e.completed_at,
    e.champion_parameters_json,
    e.challenger_parameters_json,
    e.execution_model_json,
    e.metrics_json,
    e.payload_json AS experiment_payload_json,
    s.source_kind,
    s.source_locator,
    s.source_record_key,
    s.source_hash,
    s.imported_at AS source_imported_at,
    s.payload_json AS source_payload_json
FROM experiment_records AS e
JOIN source_records AS s
    ON s.source_record_id = e.source_record_id
"""


def get_experiment_record(
    record_id: str,
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
    include_fingerprints: bool = True,
) -> dict[str, Any] | None:
    record_id = _optional_text(record_id, "record_id")
    if record_id is None:
        raise ExperimentDatabaseQueryError("record_id is required.")

    connection = open_experiment_database(
        database_path,
        read_only=True,
    )
    try:
        rows = connection.execute(
            _SELECT + " WHERE e.record_id = ?",
            (record_id,),
        ).fetchall()
    finally:
        connection.close()

    if not rows:
        return None
    if len(rows) != 1:
        raise ExperimentDatabaseQueryError(
            "Experiment record lookup returned multiple rows."
        )

    record = _row_to_record(rows[0])

    if include_fingerprints:
        integrity = verify_experiment_record_integrity(
            database_path=database_path,
            record_id=record_id,
        )
        record["fingerprints"] = {
            key: value
            for key, value in integrity.items()
            if "fingerprint" in key
        }

    return record


def search_experiment_records(
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
    record_id: str | None = None,
    test_id: str | None = None,
    proposal_id: str | None = None,
    champion_version: str | None = None,
    challenger_version: str | None = None,
    lifecycle_status: str | None = None,
    decision: str | None = None,
    source_kind: str | None = None,
    source_locator: str | None = None,
    source_record_key: str | None = None,
    include_fingerprints: bool = True,
    limit: int = DEFAULT_QUERY_LIMIT,
) -> list[dict[str, Any]]:
    filters = {
        "record_id": _optional_text(record_id, "record_id"),
        "test_id": _optional_text(test_id, "test_id"),
        "proposal_id": _optional_text(proposal_id, "proposal_id"),
        "champion_version": _optional_text(
            champion_version,
            "champion_version",
        ),
        "challenger_version": _optional_text(
            challenger_version,
            "challenger_version",
        ),
        "lifecycle_status": _optional_text(
            lifecycle_status,
            "lifecycle_status",
        ),
        "decision": _optional_text(decision, "decision"),
        "source_kind": _optional_text(source_kind, "source_kind"),
        "source_locator": _optional_text(
            source_locator,
            "source_locator",
        ),
        "source_record_key": _optional_text(
            source_record_key,
            "source_record_key",
        ),
    }
    limit = _require_limit(limit)

    column_map = {
        "record_id": "e.record_id",
        "test_id": "e.test_id",
        "proposal_id": "e.proposal_id",
        "champion_version": "e.champion_version",
        "challenger_version": "e.challenger_version",
        "lifecycle_status": "e.lifecycle_status",
        "decision": "e.decision",
        "source_kind": "s.source_kind",
        "source_locator": "s.source_locator",
        "source_record_key": "s.source_record_key",
    }

    clauses: list[str] = []
    parameters: list[Any] = []

    for field_name, value in filters.items():
        if value is not None:
            clauses.append(f"{column_map[field_name]} = ?")
            parameters.append(value)

    sql = _SELECT
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)

    sql += """
    ORDER BY
        COALESCE(e.completed_at, e.started_at, s.imported_at) DESC,
        s.imported_at DESC,
        e.record_id ASC
    LIMIT ?
    """
    parameters.append(limit)

    connection = open_experiment_database(
        database_path,
        read_only=True,
    )
    try:
        rows = connection.execute(
            sql,
            tuple(parameters),
        ).fetchall()
    finally:
        connection.close()

    records = [_row_to_record(row) for row in rows]

    if include_fingerprints:
        for record in records:
            integrity = verify_experiment_record_integrity(
                database_path=database_path,
                record_id=record["record_id"],
            )
            record["fingerprints"] = {
                key: value
                for key, value in integrity.items()
                if "fingerprint" in key
            }

    return records


def get_experiment_revisions(
    test_id: str,
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
    include_fingerprints: bool = True,
    limit: int = DEFAULT_QUERY_LIMIT,
) -> list[dict[str, Any]]:
    test_id = _optional_text(test_id, "test_id")
    if test_id is None:
        raise ExperimentDatabaseQueryError("test_id is required.")

    return search_experiment_records(
        database_path=database_path,
        test_id=test_id,
        include_fingerprints=include_fingerprints,
        limit=limit,
    )


def summarize_experiment_database(
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
) -> dict[str, Any]:
    validation = validate_experiment_database(database_path)

    connection = open_experiment_database(
        database_path,
        read_only=True,
    )
    try:
        source_records = connection.execute(
            "SELECT COUNT(*) FROM source_records"
        ).fetchone()[0]
        experiment_records = connection.execute(
            "SELECT COUNT(*) FROM experiment_records"
        ).fetchone()[0]
        unique_test_ids = connection.execute(
            "SELECT COUNT(DISTINCT test_id) FROM experiment_records"
        ).fetchone()[0]
        source_kinds = {
            row[0]: row[1]
            for row in connection.execute(
                """
                SELECT source_kind, COUNT(*)
                FROM source_records
                GROUP BY source_kind
                ORDER BY source_kind
                """
            ).fetchall()
        }
        lifecycle_statuses = {
            row[0]: row[1]
            for row in connection.execute(
                """
                SELECT lifecycle_status, COUNT(*)
                FROM experiment_records
                GROUP BY lifecycle_status
                ORDER BY lifecycle_status
                """
            ).fetchall()
        }
        decisions = {
            row[0]: row[1]
            for row in connection.execute(
                """
                SELECT decision, COUNT(*)
                FROM experiment_records
                GROUP BY decision
                ORDER BY decision
                """
            ).fetchall()
        }
    finally:
        connection.close()

    return {
        "query_version": EXPERIMENT_DATABASE_QUERY_VERSION,
        "source_records": source_records,
        "experiment_records": experiment_records,
        "unique_test_ids": unique_test_ids,
        "source_kinds": source_kinds,
        "lifecycle_statuses": lifecycle_statuses,
        "decisions": decisions,
        "database_integrity": validation["integrity_check"],
        "foreign_key_violations": validation["foreign_key_violations"],
        "source_histories_modified": False,
        "champion_mutation_performed": False,
        "automatic_promotion_performed": False,
        "automatic_rollback_performed": False,
        "real_money_execution_performed": False,
        "database_mutation_performed": False,
    }
