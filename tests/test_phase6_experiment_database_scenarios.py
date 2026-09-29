from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from python.experiment_configuration_memory import (
    has_configuration_been_tested,
)
from python.experiment_configuration_relationships import (
    get_champion_challenger_relationship,
)
from python.experiment_database import (
    EXPERIMENT_DATABASE_CAN_EXECUTE_REAL_MONEY,
    EXPERIMENT_DATABASE_CAN_PROMOTE_CHAMPION,
    EXPERIMENT_DATABASE_CAN_ROLLBACK_CHAMPION,
    EXPERIMENT_DATABASE_CONTROL_PLANE_AUTHORITY,
    open_experiment_database,
    validate_experiment_database,
)
from python.experiment_database_backfill import (
    backfill_experiment_history,
)
from python.experiment_database_dashboard import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED as DASHBOARD_AUTOMATIC_PROMOTION,
    AUTOMATIC_ROLLBACK_ALLOWED as DASHBOARD_AUTOMATIC_ROLLBACK,
    DASHBOARD_CAN_EXECUTE_REAL_MONEY,
    DASHBOARD_CAN_MUTATE_CHAMPION,
    DASHBOARD_CAN_MUTATE_DATABASE,
    DASHBOARD_CAN_PROMOTE_CHAMPION,
    DASHBOARD_CAN_ROLLBACK_CHAMPION,
    EXPERIMENT_DATABASE_DASHBOARD_CONTROL_AUTHORITY,
    EXPERIMENT_DATABASE_DASHBOARD_READ_ONLY,
    REAL_MONEY_EXECUTION_ALLOWED as DASHBOARD_REAL_MONEY,
    UNATTENDED_PROMOTION_ALLOWED as DASHBOARD_UNATTENDED_PROMOTION,
    build_experiment_database_dashboard_status,
)
from python.experiment_database_ingestion import (
    ingest_experiment_record,
)
from python.experiment_database_query import (
    get_experiment_revisions,
    search_experiment_records,
    summarize_experiment_database,
)
from python.experiment_database_reconciliation import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED as RECONCILIATION_AUTOMATIC_PROMOTION,
    AUTOMATIC_REPAIR_ALLOWED,
    AUTOMATIC_ROLLBACK_ALLOWED as RECONCILIATION_AUTOMATIC_ROLLBACK,
    DATABASE_CONTROL_AUTHORITY as RECONCILIATION_CONTROL_AUTHORITY,
    REAL_MONEY_EXECUTION_ALLOWED as RECONCILIATION_REAL_MONEY,
    UNATTENDED_PROMOTION_ALLOWED as RECONCILIATION_UNATTENDED_PROMOTION,
    reconcile_experiment_database,
)
from python.experiment_database_recovery import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED as RECOVERY_AUTOMATIC_PROMOTION,
    AUTOMATIC_ROLLBACK_ALLOWED as RECOVERY_AUTOMATIC_ROLLBACK,
    DATABASE_CONTROL_AUTHORITY as RECOVERY_CONTROL_AUTHORITY,
    REAL_MONEY_EXECUTION_ALLOWED as RECOVERY_REAL_MONEY,
    UNATTENDED_PROMOTION_ALLOWED as RECOVERY_UNATTENDED_PROMOTION,
    recover_experiment_database,
)
from python.experiment_lifecycle_linkage import (
    get_proposal_experiment_lifecycle,
)
from python.learning_experiment_database_context import (
    HISTORICAL_MEMORY_CAN_EXECUTE_REAL_MONEY,
    HISTORICAL_MEMORY_CAN_MUTATE_CHAMPION,
    HISTORICAL_MEMORY_CAN_ROLLBACK_CHAMPION,
    HISTORICAL_MEMORY_READ_ONLY,
    build_learning_experiment_database_context,
)
from python.negative_experiment_memory import (
    get_rejected_test_memory,
    lookup_rejected_configuration_memory,
)


DATABASE_PATH = Path(
    "python/experiment_database.sqlite3"
)

KNOWN_TEST_A = (
    "challenger_test_20260926_035810"
)

KNOWN_TEST_B = (
    "challenger_test_20260927_074228"
)

KNOWN_PROPOSAL_A = (
    "proposal_20260926_035710"
)

KNOWN_PROPOSAL_B = (
    "proposal_20260926_204827"
)

KNOWN_PARAMETER_ONLY_FINGERPRINT = (
    "abeccd70616c5c1bfd9079b20ec01d53672927635ade290aa12a69af00610bbe"
)

KNOWN_EXECUTION_FINGERPRINT = (
    "9d6129b142643b8e0273bbcedefc2799a88dfed866d3d3672cf8ff37183f2108"
)


def _sha256(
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


def _connect_read_only(
    path: Path,
) -> sqlite3.Connection:
    connection = sqlite3.connect(
        path.resolve().as_uri()
        + "?mode=ro",
        uri=True,
    )

    connection.row_factory = (
        sqlite3.Row
    )

    return connection


def _copy_database(
    tmp_path: Path,
    name: str = "scenario.sqlite3",
) -> Path:
    destination = (
        tmp_path
        / name
    )

    shutil.copy2(
        DATABASE_PATH,
        destination,
    )

    return destination


def _database_counts(
    path: Path,
) -> tuple[int, int]:
    connection = (
        _connect_read_only(
            path
        )
    )

    try:
        source_count = (
            connection.execute(
                """
                SELECT COUNT(*)
                FROM source_records
                """
            ).fetchone()[0]
        )

        experiment_count = (
            connection.execute(
                """
                SELECT COUNT(*)
                FROM experiment_records
                """
            ).fetchone()[0]
        )

        return (
            int(source_count),
            int(experiment_count),
        )

    finally:
        connection.close()


def _optional_json(
    value,
):
    if value is None:
        return None

    return json.loads(
        value
    )


def _configuration_snapshot(
    path: Path = DATABASE_PATH,
) -> tuple[
    dict,
    dict,
    dict,
]:
    connection = (
        _connect_read_only(
            path
        )
    )

    try:
        row = (
            connection.execute(
                """
                SELECT
                    champion_parameters_json,
                    challenger_parameters_json,
                    execution_model_json
                FROM experiment_records
                WHERE test_id = ?
                  AND execution_model_json IS NOT NULL
                ORDER BY record_id
                LIMIT 1
                """,
                (
                    KNOWN_TEST_B,
                ),
            ).fetchone()
        )

        assert row is not None

        champion = json.loads(
            row[
                "champion_parameters_json"
            ]
        )

        challenger = json.loads(
            row[
                "challenger_parameters_json"
            ]
        )

        execution = json.loads(
            row[
                "execution_model_json"
            ]
        )

        return (
            champion,
            challenger,
            execution,
        )

    finally:
        connection.close()


def _exact_replay_kwargs(
    path: Path,
) -> tuple[
    dict,
    str,
]:
    connection = (
        _connect_read_only(
            path
        )
    )

    try:
        row = (
            connection.execute(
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
                    s.source_kind,
                    s.source_locator,
                    s.source_record_key,
                    s.payload_json AS source_payload_json,
                    s.imported_at
                FROM experiment_records AS e
                JOIN source_records AS s
                  ON s.source_record_id
                   = e.source_record_id
                WHERE s.source_kind
                      = 'experiment_result'
                ORDER BY e.record_id
                LIMIT 1
                """
            ).fetchone()
        )

        assert row is not None

        kwargs = {
            "database_path": path,
            "source_kind": (
                row[
                    "source_kind"
                ]
            ),
            "source_locator": (
                row[
                    "source_locator"
                ]
            ),
            "source_record_key": (
                row[
                    "source_record_key"
                ]
            ),
            "source_payload": (
                json.loads(
                    row[
                        "source_payload_json"
                    ]
                )
            ),
            "test_id": (
                row[
                    "test_id"
                ]
            ),
            "proposal_id": (
                row[
                    "proposal_id"
                ]
            ),
            "champion_version": (
                row[
                    "champion_version"
                ]
            ),
            "challenger_version": (
                row[
                    "challenger_version"
                ]
            ),
            "lifecycle_status": (
                row[
                    "lifecycle_status"
                ]
            ),
            "decision": (
                row[
                    "decision"
                ]
            ),
            "started_at": (
                row[
                    "started_at"
                ]
            ),
            "completed_at": (
                row[
                    "completed_at"
                ]
            ),
            "champion_parameters": (
                json.loads(
                    row[
                        "champion_parameters_json"
                    ]
                )
            ),
            "challenger_parameters": (
                json.loads(
                    row[
                        "challenger_parameters_json"
                    ]
                )
            ),
            "execution_model": (
                _optional_json(
                    row[
                        "execution_model_json"
                    ]
                )
            ),
            "metrics": (
                _optional_json(
                    row[
                        "metrics_json"
                    ]
                )
            ),
            "imported_at": (
                row[
                    "imported_at"
                ]
            ),
        }

        return (
            kwargs,
            str(
                row[
                    "record_id"
                ]
            ),
        )

    finally:
        connection.close()


def _materialize_authoritative_sources(
    tmp_path: Path,
) -> Path:
    source_dir = (
        tmp_path
        / "authoritative_sources"
    )

    source_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    connection = (
        _connect_read_only(
            DATABASE_PATH
        )
    )

    try:
        rows = (
            connection.execute(
                """
                SELECT
                    source_locator,
                    source_record_key,
                    payload_json
                FROM source_records
                ORDER BY
                    source_locator,
                    source_record_key
                """
            ).fetchall()
        )

    finally:
        connection.close()

    grouped: dict[
        str,
        list[
            tuple[
                str,
                dict,
            ]
        ],
    ] = {}

    for row in rows:
        locator = str(
            row[
                "source_locator"
            ]
        )

        grouped.setdefault(
            locator,
            [],
        ).append(
            (
                str(
                    row[
                        "source_record_key"
                    ]
                ),
                json.loads(
                    row[
                        "payload_json"
                    ]
                ),
            )
        )

    for locator, records in grouped.items():
        target = (
            source_dir
            / Path(
                locator
            )
        )

        target.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        if (
            locator.replace(
                "\\",
                "/",
            )
            == "experiment_history.json"
        ):
            payload = [
                item[
                    1
                ]
                for item
                in sorted(
                    records,
                    key=lambda item: (
                        item[
                            0
                        ]
                    ),
                )
            ]

        else:
            assert (
                len(
                    records
                )
                == 1
            )

            payload = (
                records[
                    0
                ][
                    1
                ]
            )

        target.write_text(
            json.dumps(
                payload,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )

    return source_dir


def _source_hashes(
    source_dir: Path,
) -> dict[str, str]:
    return {
        path.relative_to(
            source_dir
        ).as_posix(): (
            _sha256(
                path
            )
        )
        for path
        in sorted(
            source_dir.rglob(
                "*.json"
            )
        )
    }


def _all_string_values(
    value,
) -> set[str]:
    found: set[str] = set()

    if isinstance(
        value,
        str,
    ):
        found.add(
            value
        )

    elif isinstance(
        value,
        dict,
    ):
        for key, item in value.items():
            if isinstance(
                key,
                str,
            ):
                found.add(
                    key
                )

            found.update(
                _all_string_values(
                    item
                )
            )

    elif isinstance(
        value,
        (
            list,
            tuple,
            set,
        ),
    ):
        for item in value:
            found.update(
                _all_string_values(
                    item
                )
            )

    return found


def _proposal_fixture(
    *,
    proposal_id: str,
    test_id: str,
    champion_parameters: dict,
    challenger_parameters: dict,
) -> dict:
    return {
        "proposal_id": (
            proposal_id
        ),
        "created_at": (
            "2026-09-26T00:00:00+00:00"
        ),
        "status": (
            "REJECTED"
        ),
        "champion_version": (
            "strategy_14"
        ),
        "proposed_challenger_version": (
            "strategy_14_candidate"
        ),
        "current_parameters": (
            champion_parameters
        ),
        "proposed_parameters": (
            challenger_parameters
        ),
        "reasons": [
            (
                "Deterministic Phase 6 "
                "scenario fixture."
            ),
        ],
        "evidence": {
            "ready": True,
        },
        "automatic_promotion_allowed": (
            False
        ),
        "test_id": (
            test_id
        ),
        "testing_started_at": (
            "2026-09-26T00:01:00+00:00"
        ),
        "decision": (
            "REJECTED"
        ),
        "decision_at": (
            "2026-09-26T00:02:00+00:00"
        ),
    }


def test_01_clean_query_replay_is_deterministic_and_read_only():
    before = _sha256(
        DATABASE_PATH
    )

    first = (
        search_experiment_records(
            database_path=DATABASE_PATH,
            limit=100,
        )
    )

    second = (
        search_experiment_records(
            database_path=DATABASE_PATH,
            limit=100,
        )
    )

    first_summary = (
        summarize_experiment_database(
            database_path=DATABASE_PATH,
        )
    )

    second_summary = (
        summarize_experiment_database(
            database_path=DATABASE_PATH,
        )
    )

    assert first == second
    assert first_summary == second_summary

    assert len(
        first
    ) == 5

    assert {
        record[
            "test_id"
        ]
        for record
        in first
    } == {
        KNOWN_TEST_A,
        KNOWN_TEST_B,
    }

    assert (
        _sha256(
            DATABASE_PATH
        )
        == before
    )


def test_02_exact_duplicate_ingestion_is_idempotent_without_mutation(
    tmp_path,
):
    path = _copy_database(
        tmp_path,
        "idempotency.sqlite3",
    )

    (
        kwargs,
        expected_record_id,
    ) = _exact_replay_kwargs(
        path
    )

    before = _sha256(
        path
    )

    before_counts = (
        _database_counts(
            path
        )
    )

    result = (
        ingest_experiment_record(
            **kwargs
        )
    )

    after_counts = (
        _database_counts(
            path
        )
    )

    assert (
        result[
            "record_id"
        ]
        == expected_record_id
    )

    assert (
        before_counts
        == (
            5,
            5,
        )
    )

    assert (
        after_counts
        == before_counts
    )

    assert (
        _sha256(
            path
        )
        == before
    )


def test_03_multiple_revisions_for_one_test_aggregate_deterministically():
    first_a = (
        get_experiment_revisions(
            KNOWN_TEST_A,
            database_path=DATABASE_PATH,
        )
    )

    second_a = (
        get_experiment_revisions(
            KNOWN_TEST_A,
            database_path=DATABASE_PATH,
        )
    )

    first_b = (
        get_experiment_revisions(
            KNOWN_TEST_B,
            database_path=DATABASE_PATH,
        )
    )

    second_b = (
        get_experiment_revisions(
            KNOWN_TEST_B,
            database_path=DATABASE_PATH,
        )
    )

    assert first_a == second_a
    assert first_b == second_b

    assert len(
        first_a
    ) == 2

    assert len(
        first_b
    ) == 3

    assert all(
        record[
            "decision"
        ]
        == "REJECTED"
        for record
        in (
            first_a
            + first_b
        )
    )


def test_04_tested_before_identity_is_deterministic():
    (
        _champion,
        challenger,
        execution,
    ) = (
        _configuration_snapshot()
    )

    assert (
        has_configuration_been_tested(
            parameters=challenger,
            execution_model=None,
            database_path=DATABASE_PATH,
        )
        is True
    )

    assert (
        has_configuration_been_tested(
            parameters=challenger,
            execution_model=execution,
            database_path=DATABASE_PATH,
        )
        is True
    )


def test_05_execution_model_identity_is_distinct_from_parameter_only_identity():
    (
        _champion,
        challenger,
        execution,
    ) = (
        _configuration_snapshot()
    )

    altered_execution = dict(
        execution
    )

    altered_execution[
        "phase6_scenario_variant"
    ] = (
        "not_historical"
    )

    assert (
        has_configuration_been_tested(
            parameters=challenger,
            execution_model=None,
            database_path=DATABASE_PATH,
        )
        is True
    )

    assert (
        has_configuration_been_tested(
            parameters=challenger,
            execution_model=execution,
            database_path=DATABASE_PATH,
        )
        is True
    )

    assert (
        has_configuration_been_tested(
            parameters=challenger,
            execution_model=altered_execution,
            database_path=DATABASE_PATH,
        )
        is False
    )


def test_06_rejected_configuration_memory_spans_multiple_proposal_lifecycles():
    before = _sha256(
        DATABASE_PATH
    )

    first = (
        lookup_rejected_configuration_memory(
            KNOWN_PARAMETER_ONLY_FINGERPRINT,
            database_path=DATABASE_PATH,
        )
    )

    second = (
        lookup_rejected_configuration_memory(
            KNOWN_PARAMETER_ONLY_FINGERPRINT,
            database_path=DATABASE_PATH,
        )
    )

    assert first == second

    rendered = json.dumps(
        first,
        sort_keys=True,
    )

    assert (
        KNOWN_TEST_A
        in rendered
    )

    assert (
        KNOWN_TEST_B
        in rendered
    )

    assert (
        KNOWN_PROPOSAL_A
        in rendered
    )

    assert (
        KNOWN_PROPOSAL_B
        in rendered
    )

    assert (
        "REJECTED"
        in rendered
    )

    assert (
        _sha256(
            DATABASE_PATH
        )
        == before
    )


def test_07_champion_challenger_relationship_is_deterministic():
    first = (
        get_champion_challenger_relationship(
            "strategy_14",
            "strategy_14_candidate",
            database_path=DATABASE_PATH,
        )
    )

    second = (
        get_champion_challenger_relationship(
            "strategy_14",
            "strategy_14_candidate",
            database_path=DATABASE_PATH,
        )
    )

    assert first is not None
    assert first == second

    rendered = json.dumps(
        first,
        sort_keys=True,
    )

    assert (
        KNOWN_TEST_A
        in rendered
    )

    assert (
        KNOWN_TEST_B
        in rendered
    )

    assert (
        KNOWN_PROPOSAL_A
        in rendered
    )

    assert (
        KNOWN_PROPOSAL_B
        in rendered
    )


def test_08_proposal_experiment_decision_linkage_has_no_promotion_evidence(
    tmp_path,
):
    (
        champion,
        challenger,
        _execution,
    ) = (
        _configuration_snapshot()
    )

    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    promotion_path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    proposal_path.write_text(
        json.dumps(
            [
                _proposal_fixture(
                    proposal_id=(
                        KNOWN_PROPOSAL_B
                    ),
                    test_id=(
                        KNOWN_TEST_B
                    ),
                    champion_parameters=(
                        champion
                    ),
                    challenger_parameters=(
                        challenger
                    ),
                ),
            ],
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    result = (
        get_proposal_experiment_lifecycle(
            KNOWN_PROPOSAL_B,
            database_path=DATABASE_PATH,
            proposal_history_path=(
                proposal_path
            ),
            promotion_audit_path=(
                promotion_path
            ),
        )
    )

    assert result is not None

    rendered = json.dumps(
        result,
        sort_keys=True,
    )

    assert (
        KNOWN_PROPOSAL_B
        in rendered
    )

    assert (
        KNOWN_TEST_B
        in rendered
    )

    assert (
        "REJECTED"
        in rendered
    )

    assert (
        result.get(
            "promotion_evidence_present"
        )
        is False
    )

    assert (
        not promotion_path.exists()
    )


def test_09_reconciliation_detects_clean_and_drifted_state_without_repair(
    tmp_path,
):
    source_dir = (
        _materialize_authoritative_sources(
            tmp_path
        )
    )

    source_before = (
        _source_hashes(
            source_dir
        )
    )

    database_path = (
        tmp_path
        / "reconciliation.sqlite3"
    )

    backfill_experiment_history(
        database_path=database_path,
        source_data_dir=source_dir,
    )

    assert (
        _database_counts(
            database_path
        )
        == (
            5,
            5,
        )
    )

    clean_report = (
        reconcile_experiment_database(
            database_path=database_path,
            source_data_dir=source_dir,
        )
    )

    clean_strings = (
        _all_string_values(
            clean_report
        )
    )

    assert clean_report["reconciliation_clean"] is True
    assert clean_report["evidence_fingerprints_match"] is True
    assert clean_report["source_records"]["match_count"] == 5
    assert clean_report["source_records"]["missing_count"] == 0
    assert clean_report["source_records"]["extra_count"] == 0
    assert clean_report["source_records"]["drifted_count"] == 0
    assert clean_report["experiment_records"]["match_count"] == 5
    assert clean_report["experiment_records"]["missing_count"] == 0
    assert clean_report["experiment_records"]["extra_count"] == 0
    assert clean_report["experiment_records"]["drifted_count"] == 0
    assert clean_report["automatic_repair_performed"] is False
    assert clean_report["database_control_authority"] is False

    connection = sqlite3.connect(
        database_path
    )

    try:
        record_id = (
            connection.execute(
                """
                SELECT record_id
                FROM experiment_records
                ORDER BY record_id
                LIMIT 1
                """
            ).fetchone()[0]
        )

        connection.execute(
            """
            UPDATE experiment_records
            SET metrics_json = ?
            WHERE record_id = ?
            """,
            (
                json.dumps(
                    {
                        "phase6_scenario_drift": (
                            True
                        ),
                    },
                    sort_keys=True,
                    separators=(
                        ",",
                        ":",
                    ),
                ),
                record_id,
            ),
        )

        connection.commit()

    finally:
        connection.close()

    drifted_database_hash = (
        _sha256(
            database_path
        )
    )

    drift_report = (
        reconcile_experiment_database(
            database_path=database_path,
            source_data_dir=source_dir,
        )
    )

    drift_strings = (
        _all_string_values(
            drift_report
        )
    )

    assert drift_report["reconciliation_clean"] is False
    assert drift_report["evidence_fingerprints_match"] is False
    assert drift_report["source_records"]["match_count"] == 5
    assert drift_report["source_records"]["missing_count"] == 0
    assert drift_report["source_records"]["extra_count"] == 0
    assert drift_report["source_records"]["drifted_count"] == 0
    assert drift_report["experiment_records"]["match_count"] == 4
    assert drift_report["experiment_records"]["missing_count"] == 0
    assert drift_report["experiment_records"]["extra_count"] == 0
    assert drift_report["experiment_records"]["drifted_count"] == 1
    assert len(drift_report["experiment_records"]["drifted"]) == 1
    assert drift_report["automatic_repair_performed"] is False
    assert drift_report["database_control_authority"] is False

    assert (
        _sha256(
            database_path
        )
        == drifted_database_hash
    )

    assert (
        _source_hashes(
            source_dir
        )
        == source_before
    )


def test_10_recovery_rebuilds_from_authoritative_history_and_is_restart_safe(
    tmp_path,
):
    source_dir = (
        _materialize_authoritative_sources(
            tmp_path
        )
    )

    source_before = (
        _source_hashes(
            source_dir
        )
    )

    database_path = (
        tmp_path
        / "recovery.sqlite3"
    )

    backfill_experiment_history(
        database_path=database_path,
        source_data_dir=source_dir,
    )

    assert (
        _database_counts(
            database_path
        )
        == (
            5,
            5,
        )
    )

    database_path.write_bytes(
        b"phase6 deterministic corruption"
    )

    recover_experiment_database(
        database_path=database_path,
        source_data_dir=source_dir,
    )

    validation = (
        validate_experiment_database(
            database_path
        )
    )

    assert (
        validation[
            "integrity_check"
        ]
        == "ok"
    )

    assert (
        validation[
            "foreign_key_violations"
        ]
        == 0
    )

    assert (
        _database_counts(
            database_path
        )
        == (
            5,
            5,
        )
    )

    recovered_hash = (
        _sha256(
            database_path
        )
    )

    recover_experiment_database(
        database_path=database_path,
        source_data_dir=source_dir,
    )

    assert (
        _sha256(
            database_path
        )
        == recovered_hash
    )

    assert (
        _source_hashes(
            source_dir
        )
        == source_before
    )


def test_11_learning_engine_consumes_history_read_only_without_decision_authority(
    tmp_path,
):
    path = _copy_database(
        tmp_path,
        "learning.sqlite3",
    )

    (
        champion,
        challenger,
        execution,
    ) = (
        _configuration_snapshot(
            path
        )
    )

    before = _sha256(
        path
    )

    first = (
        build_learning_experiment_database_context(
            current_parameters=(
                champion
            ),
            proposed_parameters=(
                challenger
            ),
            execution_model=(
                execution
            ),
            database_path=path,
        )
    )

    second = (
        build_learning_experiment_database_context(
            current_parameters=(
                champion
            ),
            proposed_parameters=(
                challenger
            ),
            execution_model=(
                execution
            ),
            database_path=path,
        )
    )

    assert first == second

    rendered = json.dumps(
        first,
        sort_keys=True,
    )

    assert (
        KNOWN_PARAMETER_ONLY_FINGERPRINT
        in rendered
    )

    assert (
        KNOWN_EXECUTION_FINGERPRINT
        in rendered
    )

    assert (
        _sha256(
            path
        )
        == before
    )

    assert (
        HISTORICAL_MEMORY_READ_ONLY
        is True
    )

    assert (
        HISTORICAL_MEMORY_CAN_MUTATE_CHAMPION
        is False
    )

    assert (
        HISTORICAL_MEMORY_CAN_ROLLBACK_CHAMPION
        is False
    )

    assert (
        HISTORICAL_MEMORY_CAN_EXECUTE_REAL_MONEY
        is False
    )


def test_12_dashboard_consumes_history_read_only_and_get_surface_has_no_authority(
    tmp_path,
):
    path = _copy_database(
        tmp_path,
        "dashboard.sqlite3",
    )

    before = _sha256(
        path
    )

    first = (
        build_experiment_database_dashboard_status(
            database_path=path,
        )
    )

    second = (
        build_experiment_database_dashboard_status(
            database_path=path,
        )
    )

    assert first == second

    assert (
        first[
            "available"
        ]
        is True
    )

    assert (
        first[
            "status"
        ]
        == "READ_ONLY"
    )

    assert (
        first[
            "experiment_revision_count"
        ]
        == 5
    )

    assert (
        first[
            "unique_test_count"
        ]
        == 2
    )

    assert (
        first[
            "rejected_revisions"
        ]
        == 5
    )

    assert (
        _sha256(
            path
        )
        == before
    )

    assert (
        first[
            "safety"
        ][
            "control_plane_authority"
        ]
        is False
    )

    assert (
        first[
            "safety"
        ][
            "database_mutation_allowed"
        ]
        is False
    )

    assert (
        first[
            "safety"
        ][
            "champion_mutation_allowed"
        ]
        is False
    )


def test_13_missing_and_corrupt_database_fail_closed_without_creation(
    tmp_path,
):
    missing = (
        tmp_path
        / "missing.sqlite3"
    )

    missing_result = (
        build_experiment_database_dashboard_status(
            database_path=missing,
        )
    )

    assert (
        missing_result[
            "available"
        ]
        is False
    )

    assert (
        missing_result[
            "status"
        ]
        == "UNAVAILABLE"
    )

    assert (
        not missing.exists()
    )

    corrupt = (
        tmp_path
        / "corrupt.sqlite3"
    )

    corrupt.write_bytes(
        b"not a sqlite database"
    )

    before = (
        corrupt.read_bytes()
    )

    corrupt_result = (
        build_experiment_database_dashboard_status(
            database_path=corrupt,
        )
    )

    assert (
        corrupt_result[
            "available"
        ]
        is False
    )

    assert (
        corrupt_result[
            "status"
        ]
        == "UNAVAILABLE"
    )

    assert (
        corrupt.read_bytes()
        == before
    )


def test_14_authoritative_source_histories_remain_byte_identical_through_rebuild(
    tmp_path,
):
    source_dir = (
        _materialize_authoritative_sources(
            tmp_path
        )
    )

    before = (
        _source_hashes(
            source_dir
        )
    )

    database_path = (
        tmp_path
        / "source_integrity.sqlite3"
    )

    backfill_experiment_history(
        database_path=database_path,
        source_data_dir=source_dir,
    )

    reconcile_experiment_database(
        database_path=database_path,
        source_data_dir=source_dir,
    )

    after = (
        _source_hashes(
            source_dir
        )
    )

    assert before
    assert before == after

    assert (
        _database_counts(
            database_path
        )
        == (
            5,
            5,
        )
    )


def test_15_phase6_safety_locks_remain_disabled():
    assert (
        EXPERIMENT_DATABASE_CONTROL_PLANE_AUTHORITY
        is False
    )

    assert (
        EXPERIMENT_DATABASE_CAN_PROMOTE_CHAMPION
        is False
    )

    assert (
        EXPERIMENT_DATABASE_CAN_ROLLBACK_CHAMPION
        is False
    )

    assert (
        EXPERIMENT_DATABASE_CAN_EXECUTE_REAL_MONEY
        is False
    )

    assert (
        RECOVERY_CONTROL_AUTHORITY
        is False
    )

    assert (
        RECOVERY_AUTOMATIC_PROMOTION
        is False
    )

    assert (
        RECOVERY_UNATTENDED_PROMOTION
        is False
    )

    assert (
        RECOVERY_AUTOMATIC_ROLLBACK
        is False
    )

    assert (
        RECOVERY_REAL_MONEY
        is False
    )

    assert (
        RECONCILIATION_CONTROL_AUTHORITY
        is False
    )

    assert (
        AUTOMATIC_REPAIR_ALLOWED
        is False
    )

    assert (
        RECONCILIATION_AUTOMATIC_PROMOTION
        is False
    )

    assert (
        RECONCILIATION_UNATTENDED_PROMOTION
        is False
    )

    assert (
        RECONCILIATION_AUTOMATIC_ROLLBACK
        is False
    )

    assert (
        RECONCILIATION_REAL_MONEY
        is False
    )

    assert (
        EXPERIMENT_DATABASE_DASHBOARD_READ_ONLY
        is True
    )

    assert (
        EXPERIMENT_DATABASE_DASHBOARD_CONTROL_AUTHORITY
        is False
    )

    assert (
        DASHBOARD_CAN_MUTATE_DATABASE
        is False
    )

    assert (
        DASHBOARD_CAN_MUTATE_CHAMPION
        is False
    )

    assert (
        DASHBOARD_CAN_PROMOTE_CHAMPION
        is False
    )

    assert (
        DASHBOARD_CAN_ROLLBACK_CHAMPION
        is False
    )

    assert (
        DASHBOARD_CAN_EXECUTE_REAL_MONEY
        is False
    )

    assert (
        DASHBOARD_AUTOMATIC_PROMOTION
        is False
    )

    assert (
        DASHBOARD_UNATTENDED_PROMOTION
        is False
    )

    assert (
        DASHBOARD_AUTOMATIC_ROLLBACK
        is False
    )

    assert (
        DASHBOARD_REAL_MONEY
        is False
    )

    assert (
        HISTORICAL_MEMORY_READ_ONLY
        is True
    )

    assert (
        HISTORICAL_MEMORY_CAN_MUTATE_CHAMPION
        is False
    )

    assert (
        HISTORICAL_MEMORY_CAN_ROLLBACK_CHAMPION
        is False
    )

    assert (
        HISTORICAL_MEMORY_CAN_EXECUTE_REAL_MONEY
        is False
    )


def test_real_historical_database_is_still_exactly_five_immutable_revisions():
    assert (
        _database_counts(
            DATABASE_PATH
        )
        == (
            5,
            5,
        )
    )

    connection = (
        open_experiment_database(
            DATABASE_PATH,
            read_only=True,
        )
    )

    try:
        query_only = (
            connection.execute(
                "PRAGMA query_only"
            ).fetchone()[0]
        )

        assert (
            query_only
            == 1
        )

        with pytest.raises(
            sqlite3.OperationalError
        ):
            connection.execute(
                """
                DELETE FROM experiment_records
                """
            )

    finally:
        connection.close()


def test_known_rejected_test_memory_is_stable_across_repeated_reads():
    before = _sha256(
        DATABASE_PATH
    )

    first = (
        get_rejected_test_memory(
            KNOWN_TEST_B,
            database_path=DATABASE_PATH,
        )
    )

    second = (
        get_rejected_test_memory(
            KNOWN_TEST_B,
            database_path=DATABASE_PATH,
        )
    )

    assert first is not None
    assert first == second

    rendered = json.dumps(
        first,
        sort_keys=True,
    )

    assert (
        KNOWN_TEST_B
        in rendered
    )

    assert (
        KNOWN_PROPOSAL_B
        in rendered
    )

    assert (
        "REJECTED"
        in rendered
    )

    assert (
        _sha256(
            DATABASE_PATH
        )
        == before
    )
