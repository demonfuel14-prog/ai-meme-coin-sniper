from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from python.experiment_database import EXPERIMENT_DATABASE_PATH, open_experiment_database
from python.experiment_database_fingerprints import build_configuration_fingerprint
from python.experiment_database_query import get_experiment_record

EXPERIMENT_CONFIGURATION_MEMORY_VERSION = "experiment_configuration_memory_v1"

EXPERIMENT_CONFIGURATION_MEMORY_CAN_MUTATE_DATABASE = False
EXPERIMENT_CONFIGURATION_MEMORY_CAN_PROMOTE_CHAMPION = False
EXPERIMENT_CONFIGURATION_MEMORY_CAN_ROLLBACK_CHAMPION = False
EXPERIMENT_CONFIGURATION_MEMORY_CAN_EXECUTE_REAL_MONEY = False



class ExperimentConfigurationMemoryError(RuntimeError):
    """Raised when historical configuration memory cannot be resolved safely."""


def _validate_mapping(name: str, value: Mapping[str, Any] | None, *, required: bool) -> dict[str, Any] | None:
    if value is None:
        if required:
            raise ExperimentConfigurationMemoryError(f"{name} is required.")
        return None
    if not isinstance(value, Mapping):
        raise ExperimentConfigurationMemoryError(f"{name} must be a mapping.")
    return dict(value)


def _validate_fingerprint(value: str) -> str:
    if not isinstance(value, str) or len(value) != 64:
        raise ExperimentConfigurationMemoryError("configuration_fingerprint must be a 64-character SHA-256 hex digest.")
    normalized = value.lower()
    if any(character not in "0123456789abcdef" for character in normalized):
        raise ExperimentConfigurationMemoryError("configuration_fingerprint must be hexadecimal.")
    if value != normalized:
        raise ExperimentConfigurationMemoryError("configuration_fingerprint must use lowercase hexadecimal.")
    return normalized


def _all_historical_records(*, database_path: str | Path) -> list[dict[str, Any]]:
    connection = open_experiment_database(
        Path(database_path),
        read_only=True,
    )
    try:
        rows = connection.execute(
            """
            SELECT record_id
            FROM experiment_records
            ORDER BY record_id ASC
            """
        ).fetchall()
    finally:
        connection.close()

    records: list[dict[str, Any]] = []
    for row in rows:
        record_id = str(row[0])
        record = get_experiment_record(
            record_id,
            database_path=database_path,
            include_fingerprints=True,
        )
        if record is None:
            raise ExperimentConfigurationMemoryError(
                f"Historical record {record_id!r} disappeared during read-only lookup."
            )
        records.append(record)

    return records

def _record_configuration_fingerprint(record: Mapping[str, Any]) -> str:
    fingerprints = record.get("fingerprints")
    if not isinstance(fingerprints, Mapping):
        raise ExperimentConfigurationMemoryError("Historical record is missing verified fingerprints.")
    stored = _validate_fingerprint(fingerprints.get("challenger_configuration_fingerprint"))
    parameters = _validate_mapping("historical challenger_parameters", record.get("challenger_parameters"), required=True)
    execution_model = _validate_mapping("historical execution_model", record.get("execution_model"), required=False)
    recalculated = build_configuration_fingerprint(
        parameters=parameters,
        execution_model=execution_model,
    )
    if recalculated != stored:
        raise ExperimentConfigurationMemoryError(
            f"Historical configuration fingerprint mismatch for record {record.get('record_id')!r}."
        )
    return stored


def _sort_key(record: Mapping[str, Any]) -> tuple[str, str, str]:
    return (
        str(record.get("completed_at") or record.get("started_at") or ""),
        str(record.get("imported_at") or ""),
        str(record.get("record_id") or ""),
    )


def _build_memory_result(
    *,
    configuration_fingerprint: str,
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    ordered = sorted(records, key=_sort_key)
    test_ids = sorted({str(record["test_id"]) for record in ordered})
    proposal_ids = sorted({
        str(record["proposal_id"])
        for record in ordered
        if record.get("proposal_id") is not None
    })
    decisions = sorted({
        str(record["decision"])
        for record in ordered
        if record.get("decision") is not None
    })
    statuses = sorted({
        str(record["lifecycle_status"])
        for record in ordered
        if record.get("lifecycle_status") is not None
    })
    tests: list[dict[str, Any]] = []
    for test_id in test_ids:
        revisions = [
            record
            for record in ordered
            if str(record["test_id"]) == test_id
        ]
        test_latest = revisions[-1]
        tests.append(
            {
                "test_id": test_id,
                "immutable_revision_count": len(revisions),
                "proposal_ids": sorted({
                    str(record["proposal_id"])
                    for record in revisions
                    if record.get("proposal_id") is not None
                }),
                "decisions": sorted({
                    str(record["decision"])
                    for record in revisions
                    if record.get("decision") is not None
                }),
                "lifecycle_statuses": sorted({
                    str(record["lifecycle_status"])
                    for record in revisions
                    if record.get("lifecycle_status") is not None
                }),
                "latest_record": test_latest,
            }
        )

    latest = ordered[-1] if ordered else None
    return {
        "memory_version": EXPERIMENT_CONFIGURATION_MEMORY_VERSION,
        "configuration_fingerprint": configuration_fingerprint,
        "tested_before": bool(ordered),
        "immutable_revision_count": len(ordered),
        "unique_test_count": len(test_ids),
        "test_ids": test_ids,
        "proposal_ids": proposal_ids,
        "decisions": decisions,
        "lifecycle_statuses": statuses,
        "latest_test_id": None if latest is None else latest.get("test_id"),
        "latest_proposal_id": None if latest is None else latest.get("proposal_id"),
        "latest_decision": None if latest is None else latest.get("decision"),
        "latest_lifecycle_status": None if latest is None else latest.get("lifecycle_status"),
        "latest_record": latest,
        "tests": tests,
        "records": ordered,
        "database_mutation": False,
        "champion_mutation": False,
        "automatic_promotion": False,
        "automatic_rollback": False,
        "real_money_execution": False,
    }


def lookup_configuration_fingerprint(
    configuration_fingerprint: str,
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
) -> dict[str, Any]:
    target = _validate_fingerprint(configuration_fingerprint)
    matches = []
    for record in _all_historical_records(database_path=database_path):
        if _record_configuration_fingerprint(record) == target:
            matches.append(record)
    return _build_memory_result(
        configuration_fingerprint=target,
        records=matches,
    )


def lookup_historical_configuration(
    *,
    parameters: Mapping[str, Any],
    execution_model: Mapping[str, Any] | None = None,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
) -> dict[str, Any]:
    normalized_parameters = _validate_mapping("parameters", parameters, required=True)
    normalized_execution_model = _validate_mapping("execution_model", execution_model, required=False)
    target = build_configuration_fingerprint(
        parameters=normalized_parameters,
        execution_model=normalized_execution_model,
    )
    return lookup_configuration_fingerprint(
        target,
        database_path=database_path,
    )


def has_configuration_been_tested(
    *,
    parameters: Mapping[str, Any],
    execution_model: Mapping[str, Any] | None = None,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
) -> bool:
    return bool(
        lookup_historical_configuration(
            parameters=parameters,
            execution_model=execution_model,
            database_path=database_path,
        )["tested_before"]
    )
