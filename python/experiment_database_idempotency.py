from __future__ import annotations

import sqlite3
from typing import Any, Mapping


EXPERIMENT_DATABASE_IDEMPOTENCY_VERSION = (
    "experiment_database_idempotency_v1"
)


class ExperimentDatabaseIdempotencyError(
    RuntimeError
):
    """Raised when immutable database identity is inconsistent."""


def _row_mapping(
    row: sqlite3.Row | None,
) -> dict[str, Any] | None:
    if row is None:
        return None

    return dict(row)


def _assert_expected(
    *,
    label: str,
    actual: Mapping[str, Any],
    expected: Mapping[str, Any],
) -> None:
    mismatches = [
        key
        for key, expected_value
        in expected.items()
        if actual.get(key) != expected_value
    ]

    if mismatches:
        raise ExperimentDatabaseIdempotencyError(
            f"{label} conflicts with immutable stored content: "
            + ", ".join(
                sorted(mismatches)
            )
        )


def resolve_experiment_ingestion_replay(
    *,
    connection: sqlite3.Connection,
    expected_source: Mapping[str, Any],
    expected_experiment: Mapping[str, Any],
) -> dict[str, Any] | None:
    source_record_id = str(
        expected_source[
            "source_record_id"
        ]
    )

    record_id = str(
        expected_experiment[
            "record_id"
        ]
    )

    source = _row_mapping(
        connection.execute(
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
            (
                source_record_id,
            ),
        ).fetchone()
    )

    experiment_by_record_id = (
        _row_mapping(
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
                    metrics_json,
                    source_record_id,
                    payload_json
                FROM experiment_records
                WHERE record_id = ?
                """,
                (
                    record_id,
                ),
            ).fetchone()
        )
    )

    experiment_by_source = (
        _row_mapping(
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
                    metrics_json,
                    source_record_id,
                    payload_json
                FROM experiment_records
                WHERE source_record_id = ?
                """,
                (
                    source_record_id,
                ),
            ).fetchone()
        )
    )

    if (
        source is None
        and experiment_by_record_id is None
        and experiment_by_source is None
    ):
        return None

    if source is None:
        raise ExperimentDatabaseIdempotencyError(
            "Experiment identity exists without "
            "its immutable source record."
        )

    _assert_expected(
        label="Source record",
        actual=source,
        expected=expected_source,
    )

    if experiment_by_record_id is None:
        raise ExperimentDatabaseIdempotencyError(
            "Immutable source record exists without "
            "its experiment record."
        )

    if experiment_by_source is None:
        raise ExperimentDatabaseIdempotencyError(
            "Immutable source record is not bound "
            "to an experiment record."
        )

    if (
        experiment_by_record_id[
            "record_id"
        ]
        != experiment_by_source[
            "record_id"
        ]
    ):
        raise ExperimentDatabaseIdempotencyError(
            "Experiment record identity and "
            "source binding disagree."
        )

    _assert_expected(
        label="Experiment record",
        actual=experiment_by_record_id,
        expected=expected_experiment,
    )

    _assert_expected(
        label="Source-bound experiment record",
        actual=experiment_by_source,
        expected=expected_experiment,
    )

    return {
        "idempotency_version": (
            EXPERIMENT_DATABASE_IDEMPOTENCY_VERSION
        ),
        "idempotent_replay": True,
        "source_record_id": (
            source_record_id
        ),
        "record_id": record_id,
        "imported_at": (
            source["imported_at"]
        ),
    }
