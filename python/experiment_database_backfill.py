from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from python.experiment_database import (
    EXPERIMENT_DATABASE_PATH,
    initialize_experiment_database,
    validate_experiment_database,
)
from python.experiment_database_ingestion import (
    ExperimentDatabaseIngestionError,
    ingest_experiment_record,
)
from python.storage_paths import DATA_DIR


EXPERIMENT_DATABASE_BACKFILL_VERSION = (
    "experiment_database_backfill_v1"
)

EXPERIMENT_HISTORY_FILENAME = (
    "experiment_history.json"
)

CHALLENGER_STATE_FILENAME = (
    "challenger_test_state.json"
)

CHALLENGER_RESULTS_DIRECTORY = (
    "challenger_test_results"
)

METRIC_KEYS = (
    "observations",
    "agreements",
    "differences",
    "champion_passes",
    "challenger_passes",
    "minimum_observations",
    "ready_for_evaluation",
    "sample_frozen",
)


class ExperimentDatabaseBackfillError(
    RuntimeError
):
    """Raised when historical Experiment DB backfill fails."""


def _canonical_json(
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
        raise ExperimentDatabaseBackfillError(
            "Historical source contains invalid JSON data."
        ) from exc


def _read_json(
    path: Path,
) -> Any:
    try:
        raw = path.read_bytes()

    except OSError as exc:
        raise ExperimentDatabaseBackfillError(
            f"Unable to read historical source: {path}"
        ) from exc

    try:
        return json.loads(
            raw.decode("utf-8-sig")
        )

    except (
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as exc:
        raise ExperimentDatabaseBackfillError(
            f"Historical source is invalid JSON: {path}"
        ) from exc


def _sha256_file(
    path: Path,
) -> str:
    try:
        data = path.read_bytes()

    except OSError as exc:
        raise ExperimentDatabaseBackfillError(
            f"Unable to hash historical source: {path}"
        ) from exc

    return hashlib.sha256(
        data
    ).hexdigest()


def _require_mapping(
    value: Any,
    *,
    locator: str,
) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ExperimentDatabaseBackfillError(
            f"Historical record is not an object: {locator}"
        )

    record = dict(value)

    for key in record:
        if not isinstance(key, str):
            raise ExperimentDatabaseBackfillError(
                f"Historical record has non-string key: {locator}"
            )

    _canonical_json(record)

    return record


def _require_text(
    record: Mapping[str, Any],
    key: str,
    *,
    locator: str,
) -> str:
    value = record.get(key)

    if not isinstance(value, str):
        raise ExperimentDatabaseBackfillError(
            f"{locator} requires string field {key}."
        )

    value = value.strip()

    if not value:
        raise ExperimentDatabaseBackfillError(
            f"{locator} contains empty field {key}."
        )

    return value


def _optional_text(
    record: Mapping[str, Any],
    key: str,
    *,
    locator: str,
) -> str | None:
    value = record.get(key)

    if value is None:
        return None

    if not isinstance(value, str):
        raise ExperimentDatabaseBackfillError(
            f"{locator} field {key} must be a string or null."
        )

    value = value.strip()

    if not value:
        raise ExperimentDatabaseBackfillError(
            f"{locator} contains empty field {key}."
        )

    return value


def _require_parameters(
    record: Mapping[str, Any],
    key: str,
    *,
    locator: str,
) -> dict[str, Any]:
    value = record.get(key)

    if not isinstance(value, Mapping):
        raise ExperimentDatabaseBackfillError(
            f"{locator} requires object field {key}."
        )

    result = dict(value)

    _canonical_json(result)

    return result


def _optional_mapping(
    record: Mapping[str, Any],
    key: str,
    *,
    locator: str,
) -> dict[str, Any] | None:
    value = record.get(key)

    if value is None:
        return None

    if not isinstance(value, Mapping):
        raise ExperimentDatabaseBackfillError(
            f"{locator} field {key} must be an object or null."
        )

    result = dict(value)

    _canonical_json(result)

    return result


def _nested_text(
    record: Mapping[str, Any],
    parent: str,
    key: str,
) -> str | None:
    value = record.get(parent)

    if not isinstance(value, Mapping):
        return None

    nested = value.get(key)

    if nested is None:
        return None

    if not isinstance(nested, str):
        return None

    nested = nested.strip()

    return nested or None


def _extract_started_at(
    record: Mapping[str, Any],
) -> str | None:
    value = record.get("started_at")

    if isinstance(value, str) and value.strip():
        return value.strip()

    return _nested_text(
        record,
        "draining",
        "started_at",
    )


def _extract_completed_at(
    record: Mapping[str, Any],
) -> str | None:
    for key in (
        "completed_at",
        "collection_completed_at",
    ):
        value = record.get(key)

        if isinstance(value, str) and value.strip():
            return value.strip()

    return _nested_text(
        record,
        "draining",
        "completed_at",
    )


def _extract_metrics(
    record: Mapping[str, Any],
) -> dict[str, Any] | None:
    metrics = {
        key: record[key]
        for key in METRIC_KEYS
        if key in record
    }

    if not metrics:
        return None

    _canonical_json(metrics)

    return metrics


def _build_manifest(
    source_data_dir: Path,
) -> dict[str, str]:
    files: list[Path] = []

    history_path = (
        source_data_dir
        / EXPERIMENT_HISTORY_FILENAME
    )

    state_path = (
        source_data_dir
        / CHALLENGER_STATE_FILENAME
    )

    results_dir = (
        source_data_dir
        / CHALLENGER_RESULTS_DIRECTORY
    )

    if history_path.is_file():
        files.append(history_path)

    if state_path.is_file():
        files.append(state_path)

    if results_dir.is_dir():
        files.extend(
            sorted(
                path
                for path in results_dir.glob("*.json")
                if path.is_file()
            )
        )

    return {
        path.relative_to(
            source_data_dir
        ).as_posix(): _sha256_file(path)
        for path in files
    }


def _ingest_historical_record(
    *,
    database_path: Path,
    source_kind: str,
    source_locator: str,
    source_record_key: str,
    record: Mapping[str, Any],
    imported_at: str,
) -> dict[str, Any]:
    record = _require_mapping(
        record,
        locator=source_locator,
    )

    test_id = _require_text(
        record,
        "test_id",
        locator=source_locator,
    )

    proposal_id = _optional_text(
        record,
        "proposal_id",
        locator=source_locator,
    )

    champion_version = _require_text(
        record,
        "champion_version",
        locator=source_locator,
    )

    challenger_version = _require_text(
        record,
        "challenger_version",
        locator=source_locator,
    )

    lifecycle_status = _require_text(
        record,
        "status",
        locator=source_locator,
    )

    decision = _optional_text(
        record,
        "decision",
        locator=source_locator,
    )

    champion_parameters = _require_parameters(
        record,
        "champion_parameters",
        locator=source_locator,
    )

    challenger_parameters = _require_parameters(
        record,
        "challenger_parameters",
        locator=source_locator,
    )

    execution_model = _optional_mapping(
        record,
        "execution_model",
        locator=source_locator,
    )

    try:
        return ingest_experiment_record(
            database_path=database_path,
            source_kind=source_kind,
            source_locator=source_locator,
            source_record_key=source_record_key,
            source_payload=record,
            test_id=test_id,
            proposal_id=proposal_id,
            champion_version=champion_version,
            challenger_version=challenger_version,
            lifecycle_status=lifecycle_status,
            decision=decision,
            started_at=_extract_started_at(record),
            completed_at=_extract_completed_at(record),
            champion_parameters=champion_parameters,
            challenger_parameters=challenger_parameters,
            execution_model=execution_model,
            metrics=_extract_metrics(record),
            imported_at=imported_at,
        )

    except ExperimentDatabaseIngestionError as exc:
        raise ExperimentDatabaseBackfillError(
            "Historical experiment ingestion failed for "
            f"{source_locator} / {source_record_key}."
        ) from exc


def _backfill_completed_history(
    *,
    database_path: Path,
    source_data_dir: Path,
    imported_at: str,
) -> int:
    path = (
        source_data_dir
        / EXPERIMENT_HISTORY_FILENAME
    )

    if not path.exists():
        return 0

    payload = _read_json(path)

    if not isinstance(payload, list):
        raise ExperimentDatabaseBackfillError(
            "experiment_history.json must contain a JSON list."
        )

    count = 0

    for index, raw_record in enumerate(payload):
        locator = EXPERIMENT_HISTORY_FILENAME

        record = _require_mapping(
            raw_record,
            locator=(
                f"{locator}[{index}]"
            ),
        )

        test_id = _require_text(
            record,
            "test_id",
            locator=(
                f"{locator}[{index}]"
            ),
        )

        _ingest_historical_record(
            database_path=database_path,
            source_kind="completed_experiment",
            source_locator=locator,
            source_record_key=test_id,
            record=record,
            imported_at=imported_at,
        )

        count += 1

    return count


def _backfill_result_files(
    *,
    database_path: Path,
    source_data_dir: Path,
    imported_at: str,
) -> int:
    directory = (
        source_data_dir
        / CHALLENGER_RESULTS_DIRECTORY
    )

    if not directory.exists():
        return 0

    if not directory.is_dir():
        raise ExperimentDatabaseBackfillError(
            "challenger_test_results must be a directory."
        )

    count = 0

    for path in sorted(
        directory.glob("*.json")
    ):
        if not path.is_file():
            continue

        locator = path.relative_to(
            source_data_dir
        ).as_posix()

        record = _require_mapping(
            _read_json(path),
            locator=locator,
        )

        test_id = _require_text(
            record,
            "test_id",
            locator=locator,
        )

        _ingest_historical_record(
            database_path=database_path,
            source_kind="experiment_result",
            source_locator=locator,
            source_record_key=test_id,
            record=record,
            imported_at=imported_at,
        )

        count += 1

    return count


def _backfill_active_state(
    *,
    database_path: Path,
    source_data_dir: Path,
    imported_at: str,
) -> int:
    path = (
        source_data_dir
        / CHALLENGER_STATE_FILENAME
    )

    if not path.exists():
        return 0

    record = _require_mapping(
        _read_json(path),
        locator=CHALLENGER_STATE_FILENAME,
    )

    test_id = _require_text(
        record,
        "test_id",
        locator=CHALLENGER_STATE_FILENAME,
    )

    _ingest_historical_record(
        database_path=database_path,
        source_kind="active_challenger_state",
        source_locator=CHALLENGER_STATE_FILENAME,
        source_record_key=test_id,
        record=record,
        imported_at=imported_at,
    )

    return 1


def backfill_experiment_history(
    *,
    database_path: Path = EXPERIMENT_DATABASE_PATH,
    source_data_dir: Path = DATA_DIR,
) -> dict[str, Any]:
    database_path = Path(database_path)
    source_data_dir = Path(source_data_dir)

    if database_path.exists():
        raise ExperimentDatabaseBackfillError(
            "Experiment Database already exists. "
            "Step 6 first backfill refuses to overwrite it."
        )

    if not source_data_dir.exists():
        raise ExperimentDatabaseBackfillError(
            "Historical source data directory does not exist."
        )

    source_manifest_before = _build_manifest(
        source_data_dir
    )

    if not source_manifest_before:
        raise ExperimentDatabaseBackfillError(
            "No historical experiment sources were found."
        )

    database_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=(
            f".{database_path.name}.backfill-"
        ),
        suffix=".tmp",
        dir=str(database_path.parent),
    )

    os.close(descriptor)

    temporary_path = Path(
        temporary_name
    )

    try:
        temporary_path.unlink()

        initialize_experiment_database(
            temporary_path
        )

        imported_at = datetime.now(
            timezone.utc
        ).isoformat()

        completed_count = (
            _backfill_completed_history(
                database_path=temporary_path,
                source_data_dir=source_data_dir,
                imported_at=imported_at,
            )
        )

        result_count = (
            _backfill_result_files(
                database_path=temporary_path,
                source_data_dir=source_data_dir,
                imported_at=imported_at,
            )
        )

        active_count = (
            _backfill_active_state(
                database_path=temporary_path,
                source_data_dir=source_data_dir,
                imported_at=imported_at,
            )
        )

        total_records = (
            completed_count
            + result_count
            + active_count
        )

        if total_records == 0:
            raise ExperimentDatabaseBackfillError(
                "Historical sources contained no experiment records."
            )

        validation = validate_experiment_database(
            temporary_path
        )

        if validation["integrity_check"] != "ok":
            raise ExperimentDatabaseBackfillError(
                "Staged database failed SQLite integrity validation."
            )

        if validation["foreign_key_violations"] != 0:
            raise ExperimentDatabaseBackfillError(
                "Staged database contains foreign-key violations."
            )

        source_manifest_after = _build_manifest(
            source_data_dir
        )

        if (
            source_manifest_after
            != source_manifest_before
        ):
            raise ExperimentDatabaseBackfillError(
                "Historical source files changed during backfill."
            )

        with temporary_path.open(
            "r+b"
        ) as handle:
            os.fsync(
                handle.fileno()
            )

        if database_path.exists():
            raise ExperimentDatabaseBackfillError(
                "Target database appeared during backfill."
            )

        os.replace(
            temporary_path,
            database_path,
        )

        try:
            installed_validation = (
                validate_experiment_database(
                    database_path
                )
            )

            if (
                installed_validation["integrity_check"]
                != "ok"
            ):
                raise ExperimentDatabaseBackfillError(
                    "Installed database failed integrity validation."
                )

            if (
                installed_validation[
                    "foreign_key_violations"
                ]
                != 0
            ):
                raise ExperimentDatabaseBackfillError(
                    "Installed database has foreign-key violations."
                )

        except Exception:
            try:
                database_path.unlink()
            except OSError:
                pass

            raise

        return {
            "backfill_version": (
                EXPERIMENT_DATABASE_BACKFILL_VERSION
            ),
            "database_path": str(database_path),
            "completed_experiment_records": (
                completed_count
            ),
            "experiment_result_records": (
                result_count
            ),
            "active_challenger_records": (
                active_count
            ),
            "total_experiment_records": (
                total_records
            ),
            "source_files": len(
                source_manifest_before
            ),
            "source_manifest_sha256": (
                source_manifest_before
            ),
            "database_integrity": "ok",
            "foreign_key_violations": 0,
            "source_histories_modified": False,
            "source_histories_authoritative": True,
            "champion_mutation_performed": False,
            "automatic_promotion_performed": False,
            "automatic_rollback_performed": False,
            "real_money_execution_performed": False,
        }

    except Exception:
        if temporary_path.exists():
            try:
                temporary_path.unlink()
            except OSError:
                pass

        raise
