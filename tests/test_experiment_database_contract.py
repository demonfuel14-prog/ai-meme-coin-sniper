from __future__ import annotations

import sqlite3

from python.experiment_database_contract import (
    EXPERIMENT_DATABASE_CAN_EXECUTE_REAL_MONEY,
    EXPERIMENT_DATABASE_CAN_PROMOTE_CHAMPION,
    EXPERIMENT_DATABASE_CAN_ROLLBACK_CHAMPION,
    EXPERIMENT_DATABASE_CONTROL_PLANE_AUTHORITY,
    EXPERIMENT_DATABASE_SCHEMA_SQL,
    EXPERIMENT_DATABASE_SCHEMA_VERSION,
    NORMALIZED_TABLES,
    PROVENANCE_REQUIRED_TABLES,
    SOURCE_HISTORIES_REMAIN_AUTHORITATIVE,
    SOURCE_KINDS,
    validate_experiment_database_contract,
)


EXPECTED_TABLES = set(NORMALIZED_TABLES)


def memory_database():
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(EXPERIMENT_DATABASE_SCHEMA_SQL)
    return connection


def test_contract_and_safety_boundaries():
    contract = validate_experiment_database_contract()

    assert contract["schema_version"] == 1
    assert contract["mode"] == "historical_read_model"
    assert contract["source_histories_authoritative"] is True
    assert contract["control_plane_authority"] is False

    assert contract["automatic_champion_promotion_allowed"] is False
    assert contract["unattended_promotion_allowed"] is False
    assert contract["real_money_execution_allowed"] is False
    assert contract["automatic_rollback_allowed"] is False
    assert contract["rollback_requires_manual_approval"] is True

    assert EXPERIMENT_DATABASE_CAN_PROMOTE_CHAMPION is False
    assert EXPERIMENT_DATABASE_CAN_ROLLBACK_CHAMPION is False
    assert EXPERIMENT_DATABASE_CAN_EXECUTE_REAL_MONEY is False
    assert EXPERIMENT_DATABASE_CONTROL_PLANE_AUTHORITY is False
    assert SOURCE_HISTORIES_REMAIN_AUTHORITATIVE is True


def test_schema_version_is_explicit():
    assert EXPERIMENT_DATABASE_SCHEMA_VERSION == 1


def test_required_source_families_are_present():
    required = {
        "proposal_lifecycle",
        "active_challenger_state",
        "completed_experiment",
        "experiment_observation",
        "experiment_result",
        "learning_evaluation",
        "canonical_champion",
        "promotion_audit",
        "promotion_recovery",
        "rollback_snapshot",
        "rollback_audit",
        "rollback_recovery",
    }

    assert required <= SOURCE_KINDS


def test_schema_builds_and_integrity_check_passes():
    connection = memory_database()

    try:
        result = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        assert result == ("ok",)

    finally:
        connection.close()


def test_schema_contains_exact_contract_tables():
    connection = memory_database()

    try:
        tables = {
            row[0]
            for row in connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            )
        }

        assert tables == EXPECTED_TABLES

    finally:
        connection.close()


def test_domain_tables_reference_source_provenance():
    connection = memory_database()

    try:
        for table in PROVENANCE_REQUIRED_TABLES:
            foreign_keys = list(
                connection.execute(
                    f"PRAGMA foreign_key_list({table})"
                )
            )

            assert any(
                row[2] == "source_records"
                and row[3] == "source_record_id"
                and row[4] == "source_record_id"
                for row in foreign_keys
            ), table

    finally:
        connection.close()


def test_schema_has_no_control_plane_mutation_sql():
    upper_sql = EXPERIMENT_DATABASE_SCHEMA_SQL.upper()

    assert "UPDATE " not in upper_sql
    assert "DELETE " not in upper_sql
    assert "REPLACE " not in upper_sql
    assert "DROP TABLE" not in upper_sql


def test_same_test_id_can_have_multiple_lifecycle_revisions():
    connection = memory_database()

    try:
        for index, kind in enumerate(
            (
                "active_challenger_state",
                "completed_experiment",
            ),
            start=1,
        ):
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
                    f"source-{index}",
                    kind,
                    f"source-{index}.json",
                    f"revision-{index}",
                    str(index) * 64,
                    "{}",
                    f"2026-09-29T0{index}:00:00+00:00",
                ),
            )

        common = (
            "test-1",
            "proposal-1",
            "strategy_14",
            "strategy_14_candidate",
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
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "record-1",
                *common,
                "TESTING",
                None,
                "2026-09-29T01:00:00+00:00",
                None,
                "{}",
                "{}",
                "{}",
                "{}",
                "source-1",
                "{}",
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
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "record-2",
                *common,
                "DECIDED",
                "ACCEPTED",
                "2026-09-29T01:00:00+00:00",
                "2026-09-29T02:00:00+00:00",
                "{}",
                "{}",
                "{}",
                "{}",
                "source-2",
                "{}",
            ),
        )

        rows = connection.execute(
            """
            SELECT lifecycle_status, decision
            FROM experiment_records
            WHERE test_id = ?
            ORDER BY record_id
            """,
            ("test-1",),
        ).fetchall()

        assert rows == [
            ("TESTING", None),
            ("DECIDED", "ACCEPTED"),
        ]

    finally:
        connection.close()
