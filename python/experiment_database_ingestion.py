from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Any

from python.experiment_database import (
    EXPERIMENT_DATABASE_PATH,
    open_experiment_database,
    validate_experiment_database,
)
from python.experiment_database_contract import SOURCE_KINDS


EXPERIMENT_DATABASE_INGESTION_VERSION = (
    "experiment_database_ingestion_v1"
)

EXPERIMENT_SOURCE_KINDS = frozenset(
    {
        "active_challenger_state",
        "completed_experiment",
        "experiment_result",
    }
)

EXPERIMENT_LIFECYCLE_STATUSES = frozenset(
    {
        "TESTING",
        "DRAINING",
        "EVALUATION_READY",
        "DECIDED",
        "STALE_CHAMPION",
    }
)

EXPERIMENT_DECISIONS = frozenset(
    {
        "PENDING",
        "ACCEPTED",
        "REJECTED",
    }
)


class ExperimentDatabaseIngestionError(
    RuntimeError
):
    """Raised when immutable experiment ingestion fails."""


def canonical_json(
    value: Any,
) -> str:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )

    except (TypeError, ValueError) as exc:
        raise ExperimentDatabaseIngestionError(
            "Value is not valid deterministic JSON."
        ) from exc


def build_source_hash(
    source_payload: Mapping[str, Any],
) -> str:
    payload_json = canonical_json(
        dict(source_payload)
    )

    return hashlib.sha256(
        payload_json.encode("utf-8")
    ).hexdigest()


def build_source_record_id(
    *,
    source_kind: str,
    source_locator: str,
    source_record_key: str,
    source_hash: str,
) -> str:
    identity = "\x00".join(
        (
            source_kind,
            source_locator,
            source_record_key,
            source_hash,
        )
    )

    digest = hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()

    return f"source_{digest[:32]}"


def build_experiment_record_id(
    source_record_id: str,
) -> str:
    digest = hashlib.sha256(
        (
            "experiment_record\x00"
            + source_record_id
        ).encode("utf-8")
    ).hexdigest()

    return f"experiment_{digest[:32]}"


def _require_text(
    name: str,
    value: Any,
) -> str:
    if not isinstance(value, str):
        raise ExperimentDatabaseIngestionError(
            f"{name} must be a string."
        )

    normalized = value.strip()

    if not normalized:
        raise ExperimentDatabaseIngestionError(
            f"{name} cannot be empty."
        )

    return normalized


def _optional_text(
    name: str,
    value: Any,
) -> str | None:
    if value is None:
        return None

    return _require_text(
        name,
        value,
    )


def _require_mapping(
    name: str,
    value: Any,
) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ExperimentDatabaseIngestionError(
            f"{name} must be a mapping."
        )

    result = dict(value)

    for key in result:
        if not isinstance(key, str):
            raise ExperimentDatabaseIngestionError(
                f"{name} keys must be strings."
            )

    canonical_json(result)

    return result


def _optional_mapping(
    name: str,
    value: Any,
) -> dict[str, Any] | None:
    if value is None:
        return None

    return _require_mapping(
        name,
        value,
    )


def _validate_timestamp(
    name: str,
    value: str | None,
    *,
    required: bool,
) -> str | None:
    if value is None:
        if required:
            raise ExperimentDatabaseIngestionError(
                f"{name} is required."
            )

        return None

    value = _require_text(
        name,
        value,
    )

    candidate = value

    if candidate.endswith("Z"):
        candidate = (
            candidate[:-1]
            + "+00:00"
        )

    try:
        parsed = datetime.fromisoformat(
            candidate
        )

    except ValueError as exc:
        raise ExperimentDatabaseIngestionError(
            f"{name} must be an ISO 8601 timestamp."
        ) from exc

    if (
        parsed.tzinfo is None
        or parsed.utcoffset() is None
    ):
        raise ExperimentDatabaseIngestionError(
            f"{name} must include a timezone offset."
        )

    return value


def _validate_lifecycle(
    *,
    lifecycle_status: str,
    decision: str | None,
) -> tuple[str, str | None]:
    lifecycle_status = _require_text(
        "lifecycle_status",
        lifecycle_status,
    )

    if (
        lifecycle_status
        not in EXPERIMENT_LIFECYCLE_STATUSES
    ):
        raise ExperimentDatabaseIngestionError(
            "Unsupported experiment lifecycle status."
        )

    if decision is not None:
        decision = _require_text(
            "decision",
            decision,
        )

        if decision not in EXPERIMENT_DECISIONS:
            raise ExperimentDatabaseIngestionError(
                "Unsupported experiment decision."
            )

    if lifecycle_status == "DECIDED":
        if decision not in {
            "ACCEPTED",
            "REJECTED",
        }:
            raise ExperimentDatabaseIngestionError(
                "DECIDED experiments require an "
                "ACCEPTED or REJECTED decision."
            )

    elif decision in {
        "ACCEPTED",
        "REJECTED",
    }:
        raise ExperimentDatabaseIngestionError(
            "Final experiment decisions require "
            "DECIDED lifecycle status."
        )

    if (
        lifecycle_status == "EVALUATION_READY"
        and decision not in {
            None,
            "PENDING",
        }
    ):
        raise ExperimentDatabaseIngestionError(
            "EVALUATION_READY cannot contain "
            "a final decision."
        )

    if (
        lifecycle_status == "STALE_CHAMPION"
        and decision not in {
            None,
            "PENDING",
        }
    ):
        raise ExperimentDatabaseIngestionError(
            "STALE_CHAMPION cannot contain "
            "a final Challenger decision."
        )

    return (
        lifecycle_status,
        decision,
    )


def _assert_payload_value(
    payload: Mapping[str, Any],
    *,
    payload_key: str,
    normalized_name: str,
    normalized_value: Any,
) -> None:
    if payload_key not in payload:
        return

    if (
        payload[payload_key]
        != normalized_value
    ):
        raise ExperimentDatabaseIngestionError(
            "Source payload disagrees with normalized "
            f"{normalized_name}."
        )


def _validate_payload_consistency(
    *,
    source_payload: Mapping[str, Any],
    test_id: str,
    proposal_id: str | None,
    champion_version: str,
    challenger_version: str,
    lifecycle_status: str,
    decision: str | None,
    champion_parameters: Mapping[str, Any],
    challenger_parameters: Mapping[str, Any],
    execution_model: Mapping[str, Any] | None,
) -> None:
    _assert_payload_value(
        source_payload,
        payload_key="test_id",
        normalized_name="test_id",
        normalized_value=test_id,
    )

    _assert_payload_value(
        source_payload,
        payload_key="proposal_id",
        normalized_name="proposal_id",
        normalized_value=proposal_id,
    )

    _assert_payload_value(
        source_payload,
        payload_key="champion_version",
        normalized_name="champion_version",
        normalized_value=champion_version,
    )

    _assert_payload_value(
        source_payload,
        payload_key="challenger_version",
        normalized_name="challenger_version",
        normalized_value=challenger_version,
    )

    if "status" in source_payload:
        _assert_payload_value(
            source_payload,
            payload_key="status",
            normalized_name="lifecycle_status",
            normalized_value=lifecycle_status,
        )

    if "lifecycle_status" in source_payload:
        _assert_payload_value(
            source_payload,
            payload_key="lifecycle_status",
            normalized_name="lifecycle_status",
            normalized_value=lifecycle_status,
        )

    _assert_payload_value(
        source_payload,
        payload_key="decision",
        normalized_name="decision",
        normalized_value=decision,
    )

    _assert_payload_value(
        source_payload,
        payload_key="champion_parameters",
        normalized_name="champion_parameters",
        normalized_value=dict(
            champion_parameters
        ),
    )

    _assert_payload_value(
        source_payload,
        payload_key="challenger_parameters",
        normalized_name="challenger_parameters",
        normalized_value=dict(
            challenger_parameters
        ),
    )

    _assert_payload_value(
        source_payload,
        payload_key="execution_model",
        normalized_name="execution_model",
        normalized_value=(
            None
            if execution_model is None
            else dict(execution_model)
        ),
    )


def _current_utc_timestamp() -> str:
    return datetime.now(
        timezone.utc
    ).isoformat()


def ingest_experiment_record(
    *,
    database_path: Path = EXPERIMENT_DATABASE_PATH,
    source_kind: str,
    source_locator: str,
    source_record_key: str,
    source_payload: Mapping[str, Any],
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
    execution_model: Mapping[str, Any] | None = None,
    metrics: Mapping[str, Any] | None = None,
    imported_at: str | None = None,
) -> dict[str, Any]:
    source_kind = _require_text(
        "source_kind",
        source_kind,
    )

    if source_kind not in SOURCE_KINDS:
        raise ExperimentDatabaseIngestionError(
            "Unknown Experiment Database source kind."
        )

    if source_kind not in EXPERIMENT_SOURCE_KINDS:
        raise ExperimentDatabaseIngestionError(
            "Source kind is not valid for "
            "experiment-record ingestion."
        )

    source_locator = _require_text(
        "source_locator",
        source_locator,
    )

    source_record_key = _require_text(
        "source_record_key",
        source_record_key,
    )

    test_id = _require_text(
        "test_id",
        test_id,
    )

    proposal_id = _optional_text(
        "proposal_id",
        proposal_id,
    )

    champion_version = _require_text(
        "champion_version",
        champion_version,
    )

    challenger_version = _require_text(
        "challenger_version",
        challenger_version,
    )

    (
        lifecycle_status,
        decision,
    ) = _validate_lifecycle(
        lifecycle_status=lifecycle_status,
        decision=decision,
    )

    started_at = _validate_timestamp(
        "started_at",
        started_at,
        required=False,
    )

    completed_at = _validate_timestamp(
        "completed_at",
        completed_at,
        required=False,
    )

    if imported_at is None:
        imported_at = (
            _current_utc_timestamp()
        )

    imported_at = _validate_timestamp(
        "imported_at",
        imported_at,
        required=True,
    )

    source_payload_dict = _require_mapping(
        "source_payload",
        source_payload,
    )

    champion_parameters_dict = _require_mapping(
        "champion_parameters",
        champion_parameters,
    )

    challenger_parameters_dict = _require_mapping(
        "challenger_parameters",
        challenger_parameters,
    )

    execution_model_dict = _optional_mapping(
        "execution_model",
        execution_model,
    )

    metrics_dict = _optional_mapping(
        "metrics",
        metrics,
    )

    _validate_payload_consistency(
        source_payload=source_payload_dict,
        test_id=test_id,
        proposal_id=proposal_id,
        champion_version=champion_version,
        challenger_version=challenger_version,
        lifecycle_status=lifecycle_status,
        decision=decision,
        champion_parameters=champion_parameters_dict,
        challenger_parameters=challenger_parameters_dict,
        execution_model=execution_model_dict,
    )

    source_payload_json = canonical_json(
        source_payload_dict
    )

    source_hash = hashlib.sha256(
        source_payload_json.encode("utf-8")
    ).hexdigest()

    source_record_id = build_source_record_id(
        source_kind=source_kind,
        source_locator=source_locator,
        source_record_key=source_record_key,
        source_hash=source_hash,
    )

    record_id = build_experiment_record_id(
        source_record_id
    )

    champion_parameters_json = canonical_json(
        champion_parameters_dict
    )

    challenger_parameters_json = canonical_json(
        challenger_parameters_dict
    )

    execution_model_json = (
        None
        if execution_model_dict is None
        else canonical_json(
            execution_model_dict
        )
    )

    metrics_json = (
        None
        if metrics_dict is None
        else canonical_json(
            metrics_dict
        )
    )

    database_path = Path(
        database_path
    )

    from python.experiment_database_idempotency import (
        ExperimentDatabaseIdempotencyError,
        resolve_experiment_ingestion_replay,
    )

    expected_source = {
        "source_record_id": source_record_id,
        "source_kind": source_kind,
        "source_locator": source_locator,
        "source_record_key": source_record_key,
        "source_hash": source_hash,
        "payload_json": source_payload_json,
    }

    expected_experiment = {
        "record_id": record_id,
        "test_id": test_id,
        "proposal_id": proposal_id,
        "champion_version": champion_version,
        "challenger_version": challenger_version,
        "lifecycle_status": lifecycle_status,
        "decision": decision,
        "started_at": started_at,
        "completed_at": completed_at,
        "champion_parameters_json": champion_parameters_json,
        "challenger_parameters_json": challenger_parameters_json,
        "execution_model_json": execution_model_json,
        "metrics_json": metrics_json,
        "source_record_id": source_record_id,
        "payload_json": source_payload_json,
    }

    try:
        replay_connection = open_experiment_database(
            database_path,
            read_only=True,
        )

        try:
            replay = resolve_experiment_ingestion_replay(
                connection=replay_connection,
                expected_source=expected_source,
                expected_experiment=expected_experiment,
            )
        finally:
            replay_connection.close()

    except ExperimentDatabaseIdempotencyError as exc:
        raise ExperimentDatabaseIngestionError(
            "Immutable experiment ingestion conflict."
        ) from exc

    except sqlite3.Error as exc:
        raise ExperimentDatabaseIngestionError(
            "Experiment Database replay check failed."
        ) from exc

    if replay is not None:
        validation = validate_experiment_database(
            database_path
        )

        if validation["integrity_check"] != "ok":
            raise ExperimentDatabaseIngestionError(
                "Database integrity validation failed "
                "after experiment replay."
            )

        return {
            "ingestion_version": (
                EXPERIMENT_DATABASE_INGESTION_VERSION
            ),
            "record_id": record_id,
            "source_record_id": source_record_id,
            "source_hash": source_hash,
            "source_kind": source_kind,
            "source_locator": source_locator,
            "source_record_key": source_record_key,
            "test_id": test_id,
            "proposal_id": proposal_id,
            "champion_version": champion_version,
            "challenger_version": challenger_version,
            "lifecycle_status": lifecycle_status,
            "decision": decision,
            "imported_at": replay["imported_at"],
            "idempotent_replay": True,
            "source_record_inserted": False,
            "experiment_record_inserted": False,
            "database_integrity": "ok",
            "source_histories_modified": False,
            "champion_mutation_performed": False,
            "automatic_promotion_performed": False,
            "automatic_rollback_performed": False,
            "real_money_execution_performed": False,
        }

    connection = None

    try:
        connection = open_experiment_database(
            database_path,
            read_only=False,
        )

        connection.execute(
            "BEGIN IMMEDIATE"
        )

        connection.execute(
            """
            INSERT INTO source_records (
                source_record_id,
                source_kind,
                source_locator,
                source_record_key,
                source_hash,
                payload_json,
                imported_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source_record_id,
                source_kind,
                source_locator,
                source_record_key,
                source_hash,
                source_payload_json,
                imported_at,
            ),
        )

        connection.execute(
            """
            INSERT INTO experiment_records (
                record_id,
                test_id,
                proposal_id,
                champion_version,
                challenger_version,
                lifecycle_status,
                decision,
                started_at,
                completed_at,
                champion_parameters_json,
                challenger_parameters_json,
                execution_model_json,
                metrics_json,
                source_record_id,
                payload_json
            )
            VALUES (
                ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?,
                ?, ?, ?
            )
            """,
            (
                record_id,
                test_id,
                proposal_id,
                champion_version,
                challenger_version,
                lifecycle_status,
                decision,
                started_at,
                completed_at,
                champion_parameters_json,
                challenger_parameters_json,
                execution_model_json,
                metrics_json,
                source_record_id,
                source_payload_json,
            ),
        )

        connection.commit()

    except sqlite3.IntegrityError as exc:
        if connection is not None:
            connection.rollback()

        raise ExperimentDatabaseIngestionError(
            "Immutable experiment ingestion conflict."
        ) from exc

    except sqlite3.Error as exc:
        if connection is not None:
            connection.rollback()

        raise ExperimentDatabaseIngestionError(
            "Experiment Database write failed."
        ) from exc

    finally:
        if connection is not None:
            connection.close()

    validation = validate_experiment_database(
        database_path
    )

    if validation["integrity_check"] != "ok":
        raise ExperimentDatabaseIngestionError(
            "Database integrity validation failed "
            "after experiment ingestion."
        )

    return {
        "ingestion_version": (
            EXPERIMENT_DATABASE_INGESTION_VERSION
        ),
        "record_id": record_id,
        "source_record_id": source_record_id,
        "source_hash": source_hash,
        "source_kind": source_kind,
        "source_locator": source_locator,
        "source_record_key": source_record_key,
        "test_id": test_id,
        "proposal_id": proposal_id,
        "champion_version": champion_version,
        "challenger_version": challenger_version,
        "lifecycle_status": lifecycle_status,
        "decision": decision,
        "imported_at": imported_at,
        "idempotent_replay": False,
        "source_record_inserted": True,
        "experiment_record_inserted": True,
        "database_integrity": "ok",
        "source_histories_modified": False,
        "champion_mutation_performed": False,
        "automatic_promotion_performed": False,
        "automatic_rollback_performed": False,
        "real_money_execution_performed": False,
    }
