"""Read-only Phase 6 Experiment Database dashboard status.

This module exposes historical experiment memory for observability only.
It cannot mutate the Experiment Database, Champion, proposals, promotion,
rollback, or real-money execution state.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from python.experiment_configuration_relationships import (
    summarize_champion_challenger_relationships,
)
from python.experiment_database import (
    EXPERIMENT_DATABASE_PATH,
    open_experiment_database,
    validate_experiment_database,
)
from python.experiment_database_fingerprints import (
    build_configuration_fingerprint,
)
from python.experiment_database_query import (
    summarize_experiment_database,
)
from python.experiment_lifecycle_linkage import (
    summarize_proposal_experiment_lifecycles,
)
from python.negative_experiment_memory import (
    summarize_negative_experiment_memory,
)


EXPERIMENT_DATABASE_DASHBOARD_VERSION = (
    "experiment_database_dashboard_v1"
)

EXPERIMENT_DATABASE_DASHBOARD_READ_ONLY = True
EXPERIMENT_DATABASE_DASHBOARD_CONTROL_AUTHORITY = False

AUTOMATIC_CHAMPION_PROMOTION_ALLOWED = False
UNATTENDED_PROMOTION_ALLOWED = False
AUTOMATIC_ROLLBACK_ALLOWED = False
REAL_MONEY_EXECUTION_ALLOWED = False

DASHBOARD_CAN_MUTATE_DATABASE = False
DASHBOARD_CAN_MUTATE_CHAMPION = False
DASHBOARD_CAN_ACCEPT_EXPERIMENT = False
DASHBOARD_CAN_REJECT_EXPERIMENT = False
DASHBOARD_CAN_PROMOTE_CHAMPION = False
DASHBOARD_CAN_ROLLBACK_CHAMPION = False
DASHBOARD_CAN_EXECUTE_REAL_MONEY = False


def _json_safe(
    value: Any,
) -> Any:
    if isinstance(
        value,
        Path,
    ):
        return str(value)

    if isinstance(
        value,
        dict,
    ):
        return {
            str(key): _json_safe(
                item
            )
            for key, item
            in value.items()
        }

    if isinstance(
        value,
        (list, tuple, set),
    ):
        return [
            _json_safe(
                item
            )
            for item in value
        ]

    return value


def _sha256_file(
    path: Path,
) -> str:
    digest = hashlib.sha256()

    with path.open(
        "rb"
    ) as handle:
        for chunk in iter(
            lambda: handle.read(
                1024 * 1024
            ),
            b"",
        ):
            digest.update(
                chunk
            )

    return digest.hexdigest()


def _parse_json_object(
    value: Any,
) -> dict[str, Any]:
    if isinstance(
        value,
        dict,
    ):
        return dict(value)

    if not isinstance(
        value,
        str,
    ):
        return {}

    try:
        parsed = json.loads(
            value
        )
    except (
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ):
        return {}

    if not isinstance(
        parsed,
        dict,
    ):
        return {}

    return parsed


def _build_source_evidence_identity(
    source_rows: list[dict[str, Any]],
) -> str:
    evidence = [
        {
            "source_record_id": row.get(
                "source_record_id"
            ),
            "source_kind": row.get(
                "source_kind"
            ),
            "source_locator": row.get(
                "source_locator"
            ),
            "source_record_key": row.get(
                "source_record_key"
            ),
            "source_hash": row.get(
                "source_hash"
            ),
        }
        for row in source_rows
    ]

    evidence.sort(
        key=lambda row: (
            str(
                row.get(
                    "source_record_id"
                )
            ),
            str(
                row.get(
                    "source_hash"
                )
            ),
        )
    )

    encoded = json.dumps(
        evidence,
        sort_keys=True,
        separators=(
            ",",
            ":",
        ),
        ensure_ascii=False,
    ).encode(
        "utf-8"
    )

    return hashlib.sha256(
        encoded
    ).hexdigest()


def _read_database_snapshot(
    database_path: str | Path,
) -> dict[str, Any]:
    path = Path(
        database_path
    )

    connection = (
        open_experiment_database(
            path,
            read_only=True,
        )
    )

    try:
        table_rows = (
            connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                  AND name NOT LIKE 'sqlite_%'
                ORDER BY name
                """
            ).fetchall()
        )

        tables = [
            str(row[0])
            for row in table_rows
        ]

        table_counts: dict[
            str,
            int,
        ] = {}

        for table in tables:
            safe_table = (
                '"'
                + table.replace(
                    '"',
                    '""',
                )
                + '"'
            )

            table_counts[
                table
            ] = int(
                connection.execute(
                    f"SELECT COUNT(*) FROM {safe_table}"
                ).fetchone()[0]
            )

        source_rows = []

        if (
            "source_records"
            in tables
        ):
            rows = (
                connection.execute(
                    """
                    SELECT
                        source_record_id,
                        source_kind,
                        source_locator,
                        source_record_key,
                        source_hash
                    FROM source_records
                    ORDER BY source_record_id
                    """
                ).fetchall()
            )

            source_rows = [
                {
                    "source_record_id": (
                        row[0]
                    ),
                    "source_kind": (
                        row[1]
                    ),
                    "source_locator": (
                        row[2]
                    ),
                    "source_record_key": (
                        row[3]
                    ),
                    "source_hash": (
                        row[4]
                    ),
                }
                for row in rows
            ]

        experiment_rows = []

        if (
            "experiment_records"
            in tables
        ):
            rows = (
                connection.execute(
                    """
                    SELECT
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
                        source_record_id
                    FROM experiment_records
                    ORDER BY
                        COALESCE(
                            completed_at,
                            started_at,
                            ''
                        ) DESC,
                        record_id DESC
                    """
                ).fetchall()
            )

            for row in rows:
                champion_parameters = (
                    _parse_json_object(
                        row[9]
                    )
                )

                challenger_parameters = (
                    _parse_json_object(
                        row[10]
                    )
                )

                execution_model = (
                    _parse_json_object(
                        row[11]
                    )
                )

                parameter_only_fingerprint = None
                execution_fingerprint = None

                if challenger_parameters:
                    parameter_only_fingerprint = (
                        build_configuration_fingerprint(
                            parameters=(
                                challenger_parameters
                            ),
                            execution_model=None,
                        )
                    )

                    execution_fingerprint = (
                        build_configuration_fingerprint(
                            parameters=(
                                challenger_parameters
                            ),
                            execution_model=(
                                execution_model
                                if execution_model
                                else None
                            ),
                        )
                    )

                experiment_rows.append(
                    {
                        "record_id": (
                            row[0]
                        ),
                        "test_id": (
                            row[1]
                        ),
                        "proposal_id": (
                            row[2]
                        ),
                        "champion_version": (
                            row[3]
                        ),
                        "challenger_version": (
                            row[4]
                        ),
                        "lifecycle_status": (
                            row[5]
                        ),
                        "decision": (
                            row[6]
                        ),
                        "started_at": (
                            row[7]
                        ),
                        "completed_at": (
                            row[8]
                        ),
                        "source_record_id": (
                            row[12]
                        ),
                        "champion_parameters": (
                            champion_parameters
                        ),
                        "challenger_parameters": (
                            challenger_parameters
                        ),
                        (
                            "parameter_only_"
                            "configuration_fingerprint"
                        ): (
                            parameter_only_fingerprint
                        ),
                        (
                            "execution_model_"
                            "configuration_fingerprint"
                        ): (
                            execution_fingerprint
                        ),
                    }
                )

        unique_test_ids = sorted(
            {
                str(
                    row[
                        "test_id"
                    ]
                )
                for row
                in experiment_rows
                if row.get(
                    "test_id"
                )
            }
        )

        unique_parameter_fingerprints = (
            sorted(
                {
                    str(
                        row[
                            "parameter_only_"
                            "configuration_fingerprint"
                        ]
                    )
                    for row
                    in experiment_rows
                    if row.get(
                        "parameter_only_"
                        "configuration_fingerprint"
                    )
                }
            )
        )

        unique_execution_fingerprints = (
            sorted(
                {
                    str(
                        row[
                            "execution_model_"
                            "configuration_fingerprint"
                        ]
                    )
                    for row
                    in experiment_rows
                    if row.get(
                        "execution_model_"
                        "configuration_fingerprint"
                    )
                }
            )
        )

        rejected_revisions = sum(
            1
            for row in experiment_rows
            if row.get(
                "decision"
            )
            == "REJECTED"
        )

        accepted_revisions = sum(
            1
            for row in experiment_rows
            if row.get(
                "decision"
            )
            == "ACCEPTED"
        )

        return {
            "table_counts": (
                table_counts
            ),
            "source_records": (
                source_rows
            ),
            "experiment_records": (
                experiment_rows
            ),
            "recent_experiments": (
                experiment_rows[:10]
            ),
            "unique_test_ids": (
                unique_test_ids
            ),
            "unique_test_count": (
                len(
                    unique_test_ids
                )
            ),
            (
                "unique_parameter_"
                "configuration_fingerprints"
            ): (
                unique_parameter_fingerprints
            ),
            (
                "unique_execution_"
                "configuration_fingerprints"
            ): (
                unique_execution_fingerprints
            ),
            "accepted_revisions": (
                accepted_revisions
            ),
            "rejected_revisions": (
                rejected_revisions
            ),
            "source_evidence_sha256": (
                _build_source_evidence_identity(
                    source_rows
                )
            ),
        }

    finally:
        connection.close()


def _safe_summary(
    name: str,
    function,
    **kwargs: Any,
) -> dict[str, Any]:
    try:
        value = function(
            **kwargs
        )

        return {
            "available": True,
            "name": name,
            "data": _json_safe(
                value
            ),
            "error_type": None,
        }

    except Exception as error:
        return {
            "available": False,
            "name": name,
            "data": None,
            "error_type": (
                type(error).__name__
            ),
        }


def _safety_status() -> dict[str, Any]:
    return {
        "read_only": True,
        "informational_only": True,
        "control_plane_authority": False,
        "database_mutation_allowed": False,
        "champion_mutation_allowed": False,
        "experiment_acceptance_allowed": False,
        "experiment_rejection_allowed": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "automatic_rollback_allowed": False,
        "real_money_execution_allowed": False,
    }


def build_experiment_database_dashboard_status(
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
) -> dict[str, Any]:
    """Build read-only historical Experiment Database dashboard state."""

    path = Path(
        database_path
    )

    safety = (
        _safety_status()
    )

    try:
        validation = (
            validate_experiment_database(
                path
            )
        )

        if (
            validation.get(
                "integrity_check"
            )
            != "ok"
        ):
            raise RuntimeError(
                "Experiment Database failed "
                "integrity validation."
            )

        if (
            validation.get(
                "foreign_key_violations"
            )
            != 0
        ):
            raise RuntimeError(
                "Experiment Database contains "
                "foreign-key violations."
            )

        if (
            validation.get(
                "control_plane_authority"
            )
            is not False
        ):
            raise RuntimeError(
                "Experiment Database unexpectedly "
                "has control-plane authority."
            )

        if (
            validation.get(
                "can_promote_champion"
            )
            is not False
        ):
            raise RuntimeError(
                "Experiment Database unexpectedly "
                "can promote Champion."
            )

        if (
            validation.get(
                "can_rollback_champion"
            )
            is not False
        ):
            raise RuntimeError(
                "Experiment Database unexpectedly "
                "can roll back Champion."
            )

        if (
            validation.get(
                "can_execute_real_money"
            )
            is not False
        ):
            raise RuntimeError(
                "Experiment Database unexpectedly "
                "can execute real-money trades."
            )

        snapshot = (
            _read_database_snapshot(
                path
            )
        )

        database_summary = (
            _safe_summary(
                "experiment_database",
                summarize_experiment_database,
                database_path=path,
            )
        )

        relationship_summary = (
            _safe_summary(
                (
                    "champion_challenger_"
                    "relationships"
                ),
                (
                    summarize_champion_challenger_relationships
                ),
                database_path=path,
            )
        )

        lifecycle_summary = (
            _safe_summary(
                (
                    "proposal_experiment_"
                    "lifecycles"
                ),
                (
                    summarize_proposal_experiment_lifecycles
                ),
                database_path=path,
            )
        )

        negative_memory_summary = (
            _safe_summary(
                "negative_experiment_memory",
                summarize_negative_experiment_memory,
                database_path=path,
            )
        )

        return {
            "dashboard_version": (
                EXPERIMENT_DATABASE_DASHBOARD_VERSION
            ),
            "available": True,
            "status": "READ_ONLY",
            "database_path": (
                str(path)
            ),
            "database_sha256": (
                _sha256_file(
                    path
                )
            ),
            "validation": (
                _json_safe(
                    validation
                )
            ),
            "table_counts": (
                snapshot[
                    "table_counts"
                ]
            ),
            "source_evidence_sha256": (
                snapshot[
                    "source_evidence_sha256"
                ]
            ),
            "source_records": (
                snapshot[
                    "source_records"
                ]
            ),
            "experiment_revision_count": (
                len(
                    snapshot[
                        "experiment_records"
                    ]
                )
            ),
            "unique_test_count": (
                snapshot[
                    "unique_test_count"
                ]
            ),
            "unique_test_ids": (
                snapshot[
                    "unique_test_ids"
                ]
            ),
            "accepted_revisions": (
                snapshot[
                    "accepted_revisions"
                ]
            ),
            "rejected_revisions": (
                snapshot[
                    "rejected_revisions"
                ]
            ),
            (
                "unique_parameter_"
                "configuration_fingerprints"
            ): (
                snapshot[
                    "unique_parameter_"
                    "configuration_fingerprints"
                ]
            ),
            (
                "unique_execution_"
                "configuration_fingerprints"
            ): (
                snapshot[
                    "unique_execution_"
                    "configuration_fingerprints"
                ]
            ),
            "recent_experiments": (
                snapshot[
                    "recent_experiments"
                ]
            ),
            "database_summary": (
                database_summary
            ),
            "relationship_summary": (
                relationship_summary
            ),
            "lifecycle_summary": (
                lifecycle_summary
            ),
            "negative_memory_summary": (
                negative_memory_summary
            ),
            "safety": safety,
            "error_type": None,
        }

    except Exception as error:
        return {
            "dashboard_version": (
                EXPERIMENT_DATABASE_DASHBOARD_VERSION
            ),
            "available": False,
            "status": "UNAVAILABLE",
            "database_path": (
                str(path)
            ),
            "database_sha256": None,
            "validation": None,
            "table_counts": {},
            "source_evidence_sha256": None,
            "source_records": [],
            "experiment_revision_count": 0,
            "unique_test_count": 0,
            "unique_test_ids": [],
            "accepted_revisions": 0,
            "rejected_revisions": 0,
            (
                "unique_parameter_"
                "configuration_fingerprints"
            ): [],
            (
                "unique_execution_"
                "configuration_fingerprints"
            ): [],
            "recent_experiments": [],
            "database_summary": None,
            "relationship_summary": None,
            "lifecycle_summary": None,
            "negative_memory_summary": None,
            "safety": safety,
            "error_type": (
                type(error).__name__
            ),
        }
