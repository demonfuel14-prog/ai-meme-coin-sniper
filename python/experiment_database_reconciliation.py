from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path
from typing import Any

from python.experiment_database import (
    EXPERIMENT_DATABASE_PATH,
    open_experiment_database,
    validate_experiment_database,
)
from python.experiment_database_backfill import (
    backfill_experiment_history,
)
from python.experiment_database_recovery import (
    build_authoritative_source_manifest,
)

EXPERIMENT_DATABASE_RECONCILIATION_VERSION = (
    "experiment_database_reconciliation_v1"
)

MATCH = "MATCH"
MISSING = "MISSING"
EXTRA = "EXTRA"
DRIFTED = "DRIFTED"
OUT_OF_SCOPE = "OUT_OF_SCOPE"
ABSENT = "ABSENT"
NOT_PROVIDED = "NOT_PROVIDED"

AUTOMATIC_REPAIR_ALLOWED = False
DATABASE_CONTROL_AUTHORITY = False
AUTOMATIC_CHAMPION_PROMOTION_ALLOWED = False
UNATTENDED_PROMOTION_ALLOWED = False
AUTOMATIC_ROLLBACK_ALLOWED = False
REAL_MONEY_EXECUTION_ALLOWED = False


class ExperimentDatabaseReconciliationError(RuntimeError):
    pass


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )


def _fingerprint(value: Any) -> str:
    return hashlib.sha256(
        _canonical_json(value).encode("utf-8")
    ).hexdigest()


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def _table_rows(
    database_path: Path,
    table_name: str,
) -> list[dict[str, Any]]:
    connection = open_experiment_database(
        database_path,
        read_only=True,
    )

    try:
        cursor = connection.execute(
            f'SELECT * FROM "{table_name}"'
        )

        columns = [
            item[0]
            for item in cursor.description
        ]

        rows = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

    finally:
        connection.close()

    return rows


def _semantic_source_rows(
    database_path: Path,
) -> list[dict[str, Any]]:
    rows = _table_rows(
        database_path,
        "source_records",
    )

    normalized: list[
        dict[str, Any]
    ] = []

    for row in rows:
        item = dict(row)

        # Import time is operational metadata, not immutable
        # evidence identity. A deterministic rebuild may occur
        # at a different wall-clock time.
        item.pop(
            "imported_at",
            None,
        )

        normalized.append(
            item
        )

    return sorted(
        normalized,
        key=lambda item: (
            str(
                item.get(
                    "source_record_id",
                    "",
                )
            )
        ),
    )


def _experiment_rows(
    database_path: Path,
) -> list[dict[str, Any]]:
    rows = _table_rows(
        database_path,
        "experiment_records",
    )

    return sorted(
        rows,
        key=lambda item: (
            str(
                item.get(
                    "record_id",
                    "",
                )
            )
        ),
    )


def _read_reconciliation_rows(
    database_path: Path,
) -> dict[str, list[dict[str, Any]]]:
    try:
        validate_experiment_database(
            database_path
        )

    except Exception as exc:
        raise ExperimentDatabaseReconciliationError(
            "experiment database failed integrity validation"
        ) from exc

    return {
        "source_records":
            _semantic_source_rows(
                database_path
            ),
        "experiment_records":
            _experiment_rows(
                database_path
            ),
    }


def _index_rows(
    rows: list[dict[str, Any]],
    identity_field: str,
) -> dict[str, dict[str, Any]]:
    indexed: dict[
        str,
        dict[str, Any],
    ] = {}

    for row in rows:
        identity = row.get(
            identity_field
        )

        if (
            not isinstance(
                identity,
                str,
            )
            or not identity
        ):
            raise ExperimentDatabaseReconciliationError(
                "reconciliation row is missing identity field "
                + identity_field
            )

        if identity in indexed:
            raise ExperimentDatabaseReconciliationError(
                "duplicate reconciliation identity: "
                + identity
            )

        indexed[
            identity
        ] = row

    return indexed


def _classify_rows(
    current_rows: list[dict[str, Any]],
    authoritative_rows: list[dict[str, Any]],
    *,
    identity_field: str,
) -> dict[str, Any]:
    current = _index_rows(
        current_rows,
        identity_field,
    )

    authoritative = _index_rows(
        authoritative_rows,
        identity_field,
    )

    current_ids = set(
        current
    )

    authoritative_ids = set(
        authoritative
    )

    missing = sorted(
        authoritative_ids
        - current_ids
    )

    extra = sorted(
        current_ids
        - authoritative_ids
    )

    matched: list[str] = []
    drifted: list[
        dict[str, Any]
    ] = []

    for identity in sorted(
        current_ids
        & authoritative_ids
    ):
        current_row = current[
            identity
        ]

        authoritative_row = (
            authoritative[
                identity
            ]
        )

        if (
            current_row
            == authoritative_row
        ):
            matched.append(
                identity
            )

        else:
            drifted.append(
                {
                    "identity":
                        identity,
                    "current_fingerprint":
                        _fingerprint(
                            current_row
                        ),
                    "authoritative_fingerprint":
                        _fingerprint(
                            authoritative_row
                        ),
                }
            )

    return {
        "identity_field":
            identity_field,
        "current_count":
            len(current_rows),
        "authoritative_count":
            len(
                authoritative_rows
            ),
        "match_count":
            len(matched),
        "missing_count":
            len(missing),
        "extra_count":
            len(extra),
        "drifted_count":
            len(drifted),
        "matched":
            matched,
        "missing":
            missing,
        "extra":
            extra,
        "drifted":
            drifted,
        "clean":
            not (
                missing
                or extra
                or drifted
            ),
    }


def _build_evidence_identity(
    rows: dict[
        str,
        list[dict[str, Any]],
    ],
) -> dict[str, Any]:
    source_fingerprint = (
        _fingerprint(
            rows[
                "source_records"
            ]
        )
    )

    experiment_fingerprint = (
        _fingerprint(
            rows[
                "experiment_records"
            ]
        )
    )

    combined = {
        "source_records_fingerprint":
            source_fingerprint,
        "experiment_records_fingerprint":
            experiment_fingerprint,
        "source_record_count":
            len(
                rows[
                    "source_records"
                ]
            ),
        "experiment_record_count":
            len(
                rows[
                    "experiment_records"
                ]
            ),
    }

    return {
        **combined,
        "evidence_fingerprint":
            _fingerprint(
                combined
            ),
    }


def _inspect_out_of_scope_history(
    history_kind: str,
    history_path: str | Path | None,
) -> dict[str, Any]:
    if history_path is None:
        return {
            "history_kind":
                history_kind,
            "classification":
                NOT_PROVIDED,
            "record_count":
                None,
            "sha256":
                None,
        }

    path = Path(
        history_path
    )

    if not path.exists():
        return {
            "history_kind":
                history_kind,
            "classification":
                ABSENT,
            "record_count":
                0,
            "sha256":
                None,
        }

    if not path.is_file():
        raise ExperimentDatabaseReconciliationError(
            "out-of-scope history path is not a file: "
            + str(path)
        )

    before_hash = _file_sha256(
        path
    )

    try:
        payload = json.loads(
            path.read_text(
                encoding="utf-8-sig"
            )
        )

    except Exception as exc:
        raise ExperimentDatabaseReconciliationError(
            "out-of-scope history is not valid JSON: "
            + history_kind
        ) from exc

    if isinstance(
        payload,
        list,
    ):
        record_count = len(
            payload
        )

    elif isinstance(
        payload,
        dict,
    ):
        record_count = 1

    else:
        raise ExperimentDatabaseReconciliationError(
            "out-of-scope history must contain a JSON object or list: "
            + history_kind
        )

    after_hash = _file_sha256(
        path
    )

    if (
        before_hash
        != after_hash
    ):
        raise ExperimentDatabaseReconciliationError(
            "out-of-scope history changed while being inspected: "
            + history_kind
        )

    return {
        "history_kind":
            history_kind,
        "classification":
            OUT_OF_SCOPE,
        "record_count":
            record_count,
        "sha256":
            before_hash,
    }


def _build_authoritative_rebuild(
    *,
    source_data_dir: Path,
    database_path: Path,
) -> dict[str, Any]:
    try:
        result = (
            backfill_experiment_history(
                database_path=database_path,
                source_data_dir=source_data_dir,
            )
        )

        validate_experiment_database(
            database_path
        )

    except Exception as exc:
        raise ExperimentDatabaseReconciliationError(
            "authoritative temporary database rebuild failed"
        ) from exc

    return result


def reconcile_experiment_database(
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
    source_data_dir: str | Path,
    proposal_history_path: str | Path | None = None,
    promotion_audit_path: str | Path | None = None,
    rollback_audit_path: str | Path | None = None,
) -> dict[str, Any]:
    database_path = Path(
        database_path
    )

    source_data_dir = Path(
        source_data_dir
    )

    if not source_data_dir.is_dir():
        raise ExperimentDatabaseReconciliationError(
            "authoritative source directory does not exist"
        )

    if not database_path.is_file():
        raise ExperimentDatabaseReconciliationError(
            "current experiment database does not exist"
        )

    database_hash_before = (
        _file_sha256(
            database_path
        )
    )

    try:
        current_rows = (
            _read_reconciliation_rows(
                database_path
            )
        )

        source_manifest_before = (
            build_authoritative_source_manifest(
                source_data_dir
            )
        )

    except Exception as exc:
        if isinstance(
            exc,
            ExperimentDatabaseReconciliationError,
        ):
            raise

        raise ExperimentDatabaseReconciliationError(
            "could not prepare reconciliation evidence"
        ) from exc

    proposal_before = (
        _inspect_out_of_scope_history(
            "proposal_history",
            proposal_history_path,
        )
    )

    promotion_before = (
        _inspect_out_of_scope_history(
            "promotion_audit",
            promotion_audit_path,
        )
    )

    rollback_before = (
        _inspect_out_of_scope_history(
            "rollback_audit",
            rollback_audit_path,
        )
    )

    with tempfile.TemporaryDirectory(
        prefix=(
            "experiment_database_"
            "reconciliation_"
        )
    ) as temporary_directory:
        rebuilt_database = (
            Path(
                temporary_directory
            )
            / "authoritative.sqlite3"
        )

        backfill_result = (
            _build_authoritative_rebuild(
                source_data_dir=
                    source_data_dir,
                database_path=
                    rebuilt_database,
            )
        )

        authoritative_rows = (
            _read_reconciliation_rows(
                rebuilt_database
            )
        )

    source_manifest_after = (
        build_authoritative_source_manifest(
            source_data_dir
        )
    )

    if (
        source_manifest_after
        != source_manifest_before
    ):
        raise ExperimentDatabaseReconciliationError(
            "authoritative indexed histories changed during reconciliation"
        )

    proposal_after = (
        _inspect_out_of_scope_history(
            "proposal_history",
            proposal_history_path,
        )
    )

    promotion_after = (
        _inspect_out_of_scope_history(
            "promotion_audit",
            promotion_audit_path,
        )
    )

    rollback_after = (
        _inspect_out_of_scope_history(
            "rollback_audit",
            rollback_audit_path,
        )
    )

    if (
        proposal_after
        != proposal_before
        or promotion_after
        != promotion_before
        or rollback_after
        != rollback_before
    ):
        raise ExperimentDatabaseReconciliationError(
            "out-of-scope authoritative history changed during reconciliation"
        )

    database_hash_after = (
        _file_sha256(
            database_path
        )
    )

    if (
        database_hash_after
        != database_hash_before
    ):
        raise ExperimentDatabaseReconciliationError(
            "current experiment database changed during reconciliation"
        )

    source_reconciliation = (
        _classify_rows(
            current_rows[
                "source_records"
            ],
            authoritative_rows[
                "source_records"
            ],
            identity_field=
                "source_record_id",
        )
    )

    experiment_reconciliation = (
        _classify_rows(
            current_rows[
                "experiment_records"
            ],
            authoritative_rows[
                "experiment_records"
            ],
            identity_field=
                "record_id",
        )
    )

    current_identity = (
        _build_evidence_identity(
            current_rows
        )
    )

    authoritative_identity = (
        _build_evidence_identity(
            authoritative_rows
        )
    )

    fingerprints_match = (
        current_identity[
            "evidence_fingerprint"
        ]
        == authoritative_identity[
            "evidence_fingerprint"
        ]
    )

    reconciliation_clean = (
        source_reconciliation[
            "clean"
        ]
        and experiment_reconciliation[
            "clean"
        ]
        and fingerprints_match
    )

    out_of_scope = [
        proposal_before,
        promotion_before,
        rollback_before,
    ]

    return {
        "reconciliation_version":
            EXPERIMENT_DATABASE_RECONCILIATION_VERSION,
        "database_path":
            str(
                database_path
            ),
        "database_sha256":
            database_hash_before,
        "authoritative_source_manifest":
            source_manifest_before,
        "authoritative_source_manifest_fingerprint":
            source_manifest_before[
                "fingerprint"
            ],
        "current_evidence_identity":
            current_identity,
        "authoritative_evidence_identity":
            authoritative_identity,
        "evidence_fingerprints_match":
            fingerprints_match,
        "source_records":
            source_reconciliation,
        "experiment_records":
            experiment_reconciliation,
        "out_of_scope_histories":
            out_of_scope,
        "backfill_version":
            backfill_result.get(
                "backfill_version"
            ),
        "reconciliation_clean":
            reconciliation_clean,
        "automatic_repair_allowed":
            False,
        "automatic_repair_performed":
            False,
        "database_control_authority":
            False,
        "authoritative_histories_modified":
            False,
        "automatic_champion_promotion_allowed":
            False,
        "unattended_promotion_allowed":
            False,
        "automatic_rollback_allowed":
            False,
        "real_money_execution_allowed":
            False,
    }


def summarize_experiment_database_reconciliation(
    report: dict[str, Any],
) -> dict[str, Any]:
    if (
        not isinstance(
            report,
            dict,
        )
        or report.get(
            "reconciliation_version"
        )
        != EXPERIMENT_DATABASE_RECONCILIATION_VERSION
    ):
        raise ExperimentDatabaseReconciliationError(
            "invalid reconciliation report"
        )

    source = report.get(
        "source_records"
    )

    experiment = report.get(
        "experiment_records"
    )

    out_of_scope = report.get(
        "out_of_scope_histories"
    )

    if (
        not isinstance(
            source,
            dict,
        )
        or not isinstance(
            experiment,
            dict,
        )
        or not isinstance(
            out_of_scope,
            list,
        )
    ):
        raise ExperimentDatabaseReconciliationError(
            "incomplete reconciliation report"
        )

    classifications = {
        item.get(
            "history_kind"
        ): item.get(
            "classification"
        )
        for item in out_of_scope
        if isinstance(
            item,
            dict,
        )
    }

    return {
        "reconciliation_version":
            EXPERIMENT_DATABASE_RECONCILIATION_VERSION,
        "reconciliation_clean":
            bool(
                report.get(
                    "reconciliation_clean"
                )
            ),
        "source_match_count":
            source.get(
                "match_count"
            ),
        "source_missing_count":
            source.get(
                "missing_count"
            ),
        "source_extra_count":
            source.get(
                "extra_count"
            ),
        "source_drifted_count":
            source.get(
                "drifted_count"
            ),
        "experiment_match_count":
            experiment.get(
                "match_count"
            ),
        "experiment_missing_count":
            experiment.get(
                "missing_count"
            ),
        "experiment_extra_count":
            experiment.get(
                "extra_count"
            ),
        "experiment_drifted_count":
            experiment.get(
                "drifted_count"
            ),
        "evidence_fingerprints_match":
            bool(
                report.get(
                    "evidence_fingerprints_match"
                )
            ),
        "out_of_scope_classifications":
            classifications,
        "automatic_repair_performed":
            False,
        "database_control_authority":
            False,
    }