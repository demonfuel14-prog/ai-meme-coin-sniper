from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from python.experiment_database import (
    EXPERIMENT_DATABASE_PATH,
    open_experiment_database,
    validate_experiment_database,
)
from python.experiment_database_ingestion import (
    _validate_payload_consistency,
    build_experiment_record_id,
    build_source_hash,
    build_source_record_id,
    canonical_json,
)


EXPERIMENT_DATABASE_FINGERPRINT_VERSION = (
    "experiment_database_fingerprint_v1"
)


class ExperimentDatabaseFingerprintError(RuntimeError):
    """Raised when immutable experiment provenance fails validation."""


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _require_mapping(
    value: Any,
    *,
    field_name: str,
) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ExperimentDatabaseFingerprintError(
            f"{field_name} must be a mapping."
        )
    return dict(value)


def _parse_canonical_json(
    value: str | None,
    *,
    field_name: str,
    allow_none: bool = False,
) -> Any:
    if value is None:
        if allow_none:
            return None
        raise ExperimentDatabaseFingerprintError(
            f"{field_name} cannot be null."
        )

    if not isinstance(value, str):
        raise ExperimentDatabaseFingerprintError(
            f"{field_name} must be JSON text."
        )

    try:
        parsed = json.loads(value)
    except (TypeError, ValueError) as exc:
        raise ExperimentDatabaseFingerprintError(
            f"{field_name} is not valid JSON."
        ) from exc

    try:
        expected = canonical_json(parsed)
    except (TypeError, ValueError) as exc:
        raise ExperimentDatabaseFingerprintError(
            f"{field_name} cannot be canonicalized."
        ) from exc

    if value != expected:
        raise ExperimentDatabaseFingerprintError(
            f"{field_name} is not canonical JSON."
        )

    return parsed


def build_parameter_fingerprint(
    parameters: Mapping[str, Any],
) -> str:
    """Return the deterministic SHA-256 fingerprint for parameters."""
    normalized = _require_mapping(
        parameters,
        field_name="parameters",
    )
    return _sha256_text(
        canonical_json(normalized)
    )


def build_configuration_fingerprint(
    *,
    parameters: Mapping[str, Any],
    execution_model: Mapping[str, Any] | None = None,
) -> str:
    """Fingerprint a tested parameter set plus its execution model."""
    normalized_parameters = _require_mapping(
        parameters,
        field_name="parameters",
    )
    normalized_execution_model = (
        None
        if execution_model is None
        else _require_mapping(
            execution_model,
            field_name="execution_model",
        )
    )

    payload = {
        "fingerprint_version": (
            EXPERIMENT_DATABASE_FINGERPRINT_VERSION
        ),
        "parameters": normalized_parameters,
        "execution_model": normalized_execution_model,
    }

    return _sha256_text(
        canonical_json(payload)
    )


def build_normalized_experiment_fingerprint(
    *,
    source_record_id: str,
    test_id: str,
    proposal_id: str | None,
    champion_version: str,
    challenger_version: str,
    lifecycle_status: str,
    decision: str | None,
    started_at: str | None,
    completed_at: str | None,
    champion_parameters: Mapping[str, Any],
    challenger_parameters: Mapping[str, Any],
    execution_model: Mapping[str, Any] | None,
    metrics: Mapping[str, Any] | None,
) -> str:
    """Fingerprint the complete normalized immutable experiment record."""
    payload = {
        "fingerprint_version": (
            EXPERIMENT_DATABASE_FINGERPRINT_VERSION
        ),
        "source_record_id": source_record_id,
        "test_id": test_id,
        "proposal_id": proposal_id,
        "champion_version": champion_version,
        "challenger_version": challenger_version,
        "lifecycle_status": lifecycle_status,
        "decision": decision,
        "started_at": started_at,
        "completed_at": completed_at,
        "champion_parameters": _require_mapping(
            champion_parameters,
            field_name="champion_parameters",
        ),
        "challenger_parameters": _require_mapping(
            challenger_parameters,
            field_name="challenger_parameters",
        ),
        "execution_model": (
            None
            if execution_model is None
            else _require_mapping(
                execution_model,
                field_name="execution_model",
            )
        ),
        "metrics": (
            None
            if metrics is None
            else _require_mapping(
                metrics,
                field_name="metrics",
            )
        ),
    }

    return _sha256_text(
        canonical_json(payload)
    )


def build_provenance_fingerprint(
    *,
    source_record_id: str,
    source_kind: str,
    source_locator: str,
    source_record_key: str,
    source_hash: str,
    imported_at: str,
    experiment_record_id: str,
    normalized_experiment_fingerprint: str,
) -> str:
    """Bind immutable source provenance to a normalized experiment."""
    payload = {
        "fingerprint_version": (
            EXPERIMENT_DATABASE_FINGERPRINT_VERSION
        ),
        "source_record_id": source_record_id,
        "source_kind": source_kind,
        "source_locator": source_locator,
        "source_record_key": source_record_key,
        "source_hash": source_hash,
        "imported_at": imported_at,
        "experiment_record_id": experiment_record_id,
        "normalized_experiment_fingerprint": (
            normalized_experiment_fingerprint
        ),
    }

    return _sha256_text(
        canonical_json(payload)
    )


def _open_read_only(
    database_path: Path,
) -> sqlite3.Connection:
    connection = open_experiment_database(
        Path(database_path),
        read_only=True,
    )
    connection.row_factory = sqlite3.Row
    return connection


def verify_source_record_integrity(
    *,
    database_path: Path = EXPERIMENT_DATABASE_PATH,
    source_record_id: str,
) -> dict[str, Any]:
    """Recompute and verify one immutable source record."""
    connection = _open_read_only(
        Path(database_path)
    )

    try:
        row = connection.execute(
            """
            SELECT
                source_record_id,
                source_kind,
                source_locator,
                source_record_key,
                source_hash,
                payload_json,
                imported_at
            FROM source_records
            WHERE source_record_id = ?
            """,
            (source_record_id,),
        ).fetchone()
    finally:
        connection.close()

    if row is None:
        raise ExperimentDatabaseFingerprintError(
            "Source record does not exist."
        )

    source_payload = _parse_canonical_json(
        row["payload_json"],
        field_name="source payload_json",
    )

    source_payload = _require_mapping(
        source_payload,
        field_name="source payload",
    )

    calculated_source_hash = build_source_hash(
        source_payload
    )

    if calculated_source_hash != row["source_hash"]:
        raise ExperimentDatabaseFingerprintError(
            "Source payload fingerprint mismatch."
        )

    calculated_source_record_id = (
        build_source_record_id(
            source_kind=row["source_kind"],
            source_locator=row["source_locator"],
            source_record_key=row["source_record_key"],
            source_hash=calculated_source_hash,
        )
    )

    if (
        calculated_source_record_id
        != row["source_record_id"]
    ):
        raise ExperimentDatabaseFingerprintError(
            "Source record identity fingerprint mismatch."
        )

    return {
        "fingerprint_version": (
            EXPERIMENT_DATABASE_FINGERPRINT_VERSION
        ),
        "source_record_id": row["source_record_id"],
        "source_kind": row["source_kind"],
        "source_locator": row["source_locator"],
        "source_record_key": row["source_record_key"],
        "source_payload_fingerprint": (
            calculated_source_hash
        ),
        "source_identity_verified": True,
        "source_payload_verified": True,
        "database_mutation_performed": False,
    }


def verify_experiment_record_integrity(
    *,
    database_path: Path = EXPERIMENT_DATABASE_PATH,
    record_id: str,
) -> dict[str, Any]:
    """Verify source, normalized record, parameters, and provenance."""
    connection = _open_read_only(
        Path(database_path)
    )

    try:
        row = connection.execute(
            """
            SELECT
                e.record_id,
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
                e.source_record_id,
                e.payload_json AS experiment_payload_json,
                s.source_kind,
                s.source_locator,
                s.source_record_key,
                s.source_hash,
                s.imported_at,
                s.payload_json AS source_payload_json
            FROM experiment_records AS e
            JOIN source_records AS s
                ON s.source_record_id = e.source_record_id
            WHERE e.record_id = ?
            """,
            (record_id,),
        ).fetchone()
    finally:
        connection.close()

    if row is None:
        raise ExperimentDatabaseFingerprintError(
            "Experiment record does not exist or has broken provenance."
        )

    source_payload = _parse_canonical_json(
        row["source_payload_json"],
        field_name="source payload_json",
    )
    source_payload = _require_mapping(
        source_payload,
        field_name="source payload",
    )

    experiment_payload = _parse_canonical_json(
        row["experiment_payload_json"],
        field_name="experiment payload_json",
    )
    experiment_payload = _require_mapping(
        experiment_payload,
        field_name="experiment payload",
    )

    if experiment_payload != source_payload:
        raise ExperimentDatabaseFingerprintError(
            "Experiment payload no longer matches its source payload."
        )

    calculated_source_hash = build_source_hash(
        source_payload
    )

    if calculated_source_hash != row["source_hash"]:
        raise ExperimentDatabaseFingerprintError(
            "Source payload fingerprint mismatch."
        )

    calculated_source_record_id = (
        build_source_record_id(
            source_kind=row["source_kind"],
            source_locator=row["source_locator"],
            source_record_key=row["source_record_key"],
            source_hash=calculated_source_hash,
        )
    )

    if (
        calculated_source_record_id
        != row["source_record_id"]
    ):
        raise ExperimentDatabaseFingerprintError(
            "Source record identity fingerprint mismatch."
        )

    calculated_record_id = (
        build_experiment_record_id(
            row["source_record_id"]
        )
    )

    if calculated_record_id != row["record_id"]:
        raise ExperimentDatabaseFingerprintError(
            "Experiment record identity fingerprint mismatch."
        )

    champion_parameters = _parse_canonical_json(
        row["champion_parameters_json"],
        field_name="champion_parameters_json",
    )
    champion_parameters = _require_mapping(
        champion_parameters,
        field_name="champion_parameters",
    )

    challenger_parameters = _parse_canonical_json(
        row["challenger_parameters_json"],
        field_name="challenger_parameters_json",
    )
    challenger_parameters = _require_mapping(
        challenger_parameters,
        field_name="challenger_parameters",
    )

    execution_model = _parse_canonical_json(
        row["execution_model_json"],
        field_name="execution_model_json",
        allow_none=True,
    )
    if execution_model is not None:
        execution_model = _require_mapping(
            execution_model,
            field_name="execution_model",
        )

    metrics = _parse_canonical_json(
        row["metrics_json"],
        field_name="metrics_json",
        allow_none=True,
    )
    if metrics is not None:
        metrics = _require_mapping(
            metrics,
            field_name="metrics",
        )

    try:
        _validate_payload_consistency(
            source_payload=source_payload,
            test_id=row["test_id"],
            proposal_id=row["proposal_id"],
            champion_version=row["champion_version"],
            challenger_version=row["challenger_version"],
            lifecycle_status=row["lifecycle_status"],
            decision=row["decision"],
            champion_parameters=champion_parameters,
            challenger_parameters=challenger_parameters,
            execution_model=execution_model,
        )
    except Exception as exc:
        raise ExperimentDatabaseFingerprintError(
            "Normalized experiment fields no longer match "
            "their immutable source payload."
        ) from exc

    champion_parameters_fingerprint = (
        build_parameter_fingerprint(
            champion_parameters
        )
    )
    challenger_parameters_fingerprint = (
        build_parameter_fingerprint(
            challenger_parameters
        )
    )
    challenger_configuration_fingerprint = (
        build_configuration_fingerprint(
            parameters=challenger_parameters,
            execution_model=execution_model,
        )
    )

    normalized_experiment_fingerprint = (
        build_normalized_experiment_fingerprint(
            source_record_id=row["source_record_id"],
            test_id=row["test_id"],
            proposal_id=row["proposal_id"],
            champion_version=row["champion_version"],
            challenger_version=row["challenger_version"],
            lifecycle_status=row["lifecycle_status"],
            decision=row["decision"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
            champion_parameters=champion_parameters,
            challenger_parameters=challenger_parameters,
            execution_model=execution_model,
            metrics=metrics,
        )
    )

    provenance_fingerprint = (
        build_provenance_fingerprint(
            source_record_id=row["source_record_id"],
            source_kind=row["source_kind"],
            source_locator=row["source_locator"],
            source_record_key=row["source_record_key"],
            source_hash=calculated_source_hash,
            imported_at=row["imported_at"],
            experiment_record_id=row["record_id"],
            normalized_experiment_fingerprint=(
                normalized_experiment_fingerprint
            ),
        )
    )

    return {
        "fingerprint_version": (
            EXPERIMENT_DATABASE_FINGERPRINT_VERSION
        ),
        "record_id": row["record_id"],
        "source_record_id": row["source_record_id"],
        "test_id": row["test_id"],
        "source_payload_fingerprint": (
            calculated_source_hash
        ),
        "champion_parameters_fingerprint": (
            champion_parameters_fingerprint
        ),
        "challenger_parameters_fingerprint": (
            challenger_parameters_fingerprint
        ),
        "challenger_configuration_fingerprint": (
            challenger_configuration_fingerprint
        ),
        "normalized_experiment_fingerprint": (
            normalized_experiment_fingerprint
        ),
        "provenance_fingerprint": (
            provenance_fingerprint
        ),
        "source_identity_verified": True,
        "source_payload_verified": True,
        "normalized_record_verified": True,
        "provenance_verified": True,
        "database_mutation_performed": False,
    }


def audit_experiment_database_integrity(
    database_path: Path = EXPERIMENT_DATABASE_PATH,
) -> dict[str, Any]:
    """Verify every current source and experiment record read-only."""
    database_path = Path(database_path)

    validation = validate_experiment_database(
        database_path
    )

    connection = _open_read_only(
        database_path
    )

    try:
        source_ids = [
            row[0]
            for row in connection.execute(
                """
                SELECT source_record_id
                FROM source_records
                ORDER BY source_record_id
                """
            ).fetchall()
        ]

        experiment_ids = [
            row[0]
            for row in connection.execute(
                """
                SELECT record_id
                FROM experiment_records
                ORDER BY record_id
                """
            ).fetchall()
        ]
    finally:
        connection.close()

    source_results = [
        verify_source_record_integrity(
            database_path=database_path,
            source_record_id=source_record_id,
        )
        for source_record_id in source_ids
    ]

    experiment_results = [
        verify_experiment_record_integrity(
            database_path=database_path,
            record_id=record_id,
        )
        for record_id in experiment_ids
    ]

    normalized_fingerprints = {
        item["normalized_experiment_fingerprint"]
        for item in experiment_results
    }

    provenance_fingerprints = {
        item["provenance_fingerprint"]
        for item in experiment_results
    }

    if (
        len(normalized_fingerprints)
        != len(experiment_results)
    ):
        raise ExperimentDatabaseFingerprintError(
            "Normalized experiment fingerprint collision detected."
        )

    if (
        len(provenance_fingerprints)
        != len(experiment_results)
    ):
        raise ExperimentDatabaseFingerprintError(
            "Experiment provenance fingerprint collision detected."
        )

    return {
        "fingerprint_version": (
            EXPERIMENT_DATABASE_FINGERPRINT_VERSION
        ),
        "source_records_verified": len(
            source_results
        ),
        "experiment_records_verified": len(
            experiment_results
        ),
        "unique_normalized_experiment_fingerprints": len(
            normalized_fingerprints
        ),
        "unique_provenance_fingerprints": len(
            provenance_fingerprints
        ),
        "database_integrity": validation[
            "integrity_check"
        ],
        "foreign_key_violations": validation[
            "foreign_key_violations"
        ],
        "source_histories_modified": False,
        "champion_mutation_performed": False,
        "automatic_promotion_performed": False,
        "automatic_rollback_performed": False,
        "real_money_execution_performed": False,
        "database_mutation_performed": False,
    }
