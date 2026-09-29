from __future__ import annotations

import json
from pathlib import Path

import pytest

from python.experiment_database import (
    initialize_experiment_database,
    open_experiment_database,
)
from python.experiment_database_ingestion import (
    EXPERIMENT_DATABASE_INGESTION_VERSION,
    ExperimentDatabaseIngestionError,
    build_experiment_record_id,
    build_source_hash,
    build_source_record_id,
    canonical_json,
    ingest_experiment_record,
)


def make_database(
    tmp_path: Path,
) -> Path:
    path = (
        tmp_path
        / "experiment_database.sqlite3"
    )

    initialize_experiment_database(
        path
    )

    return path


def base_payload():
    return {
        "test_id": "challenger_test_20260929_010203",
        "proposal_id": "proposal_20260929_010100",
        "champion_version": "strategy_14",
        "challenger_version": "strategy_14_candidate",
        "champion_parameters": {
            "score_threshold": 65,
        },
        "challenger_parameters": {
            "score_threshold": 75,
        },
        "execution_model": {
            "version": "execution_v1",
            "default_network_fee_usd": 0.01,
            "default_slippage_pct": 0.5,
        },
        "status": "EVALUATION_READY",
        "decision": "PENDING",
        "observations": 100,
        "agreements": 80,
        "differences": 20,
    }


def base_kwargs(
    path: Path,
):
    payload = base_payload()

    return {
        "database_path": path,
        "source_kind": "experiment_result",
        "source_locator": (
            "challenger_test_results/"
            "challenger_test_20260929_010203_result.json"
        ),
        "source_record_key": (
            "challenger_test_20260929_010203"
        ),
        "source_payload": payload,
        "test_id": payload["test_id"],
        "proposal_id": payload["proposal_id"],
        "champion_version": payload["champion_version"],
        "challenger_version": payload["challenger_version"],
        "lifecycle_status": payload["status"],
        "decision": payload["decision"],
        "started_at": (
            "2026-09-29T01:02:03+00:00"
        ),
        "completed_at": (
            "2026-09-29T01:12:03+00:00"
        ),
        "champion_parameters": (
            payload["champion_parameters"]
        ),
        "challenger_parameters": (
            payload["challenger_parameters"]
        ),
        "execution_model": (
            payload["execution_model"]
        ),
        "metrics": {
            "observations": 100,
            "agreements": 80,
            "differences": 20,
        },
        "imported_at": (
            "2026-09-29T06:30:00+00:00"
        ),
    }


def test_canonical_json_is_deterministic():
    left = canonical_json(
        {
            "b": 2,
            "a": {
                "y": 2,
                "x": 1,
            },
        }
    )

    right = canonical_json(
        {
            "a": {
                "x": 1,
                "y": 2,
            },
            "b": 2,
        }
    )

    assert left == right


def test_source_hash_is_deterministic():
    first = build_source_hash(
        {
            "b": 2,
            "a": 1,
        }
    )

    second = build_source_hash(
        {
            "a": 1,
            "b": 2,
        }
    )

    assert first == second
    assert len(first) == 64


def test_record_ids_are_deterministic():
    source_hash = "a" * 64

    first = build_source_record_id(
        source_kind="experiment_result",
        source_locator="result.json",
        source_record_key="test-1",
        source_hash=source_hash,
    )

    second = build_source_record_id(
        source_kind="experiment_result",
        source_locator="result.json",
        source_record_key="test-1",
        source_hash=source_hash,
    )

    assert first == second
    assert first.startswith("source_")

    record_first = build_experiment_record_id(
        first
    )

    record_second = build_experiment_record_id(
        second
    )

    assert record_first == record_second
    assert record_first.startswith("experiment_")


def test_ingest_experiment_record_atomically(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    result = ingest_experiment_record(
        **kwargs
    )

    assert result["ingestion_version"] == (
        EXPERIMENT_DATABASE_INGESTION_VERSION
    )

    assert result["test_id"] == (
        kwargs["test_id"]
    )

    assert result["database_integrity"] == "ok"
    assert result["source_histories_modified"] is False
    assert result["champion_mutation_performed"] is False
    assert result["automatic_promotion_performed"] is False
    assert result["automatic_rollback_performed"] is False
    assert result["real_money_execution_performed"] is False

    connection = open_experiment_database(
        path,
        read_only=True,
    )

    try:
        source_count = connection.execute(
            "SELECT COUNT(*) FROM source_records"
        ).fetchone()[0]

        experiment_count = connection.execute(
            "SELECT COUNT(*) FROM experiment_records"
        ).fetchone()[0]

        assert source_count == 1
        assert experiment_count == 1

        row = connection.execute(
            """
            SELECT *
            FROM experiment_records
            """
        ).fetchone()

        assert row["test_id"] == kwargs["test_id"]
        assert row["proposal_id"] == kwargs["proposal_id"]
        assert row["champion_version"] == "strategy_14"
        assert row["challenger_version"] == (
            "strategy_14_candidate"
        )
        assert row["lifecycle_status"] == (
            "EVALUATION_READY"
        )
        assert row["decision"] == "PENDING"

    finally:
        connection.close()


def test_source_payload_and_normalized_json_are_preserved(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    result = ingest_experiment_record(
        **kwargs
    )

    connection = open_experiment_database(
        path,
        read_only=True,
    )

    try:
        source = connection.execute(
            """
            SELECT *
            FROM source_records
            WHERE source_record_id = ?
            """,
            (
                result["source_record_id"],
            ),
        ).fetchone()

        experiment = connection.execute(
            """
            SELECT *
            FROM experiment_records
            WHERE record_id = ?
            """,
            (
                result["record_id"],
            ),
        ).fetchone()

        assert json.loads(
            source["payload_json"]
        ) == kwargs["source_payload"]

        assert json.loads(
            experiment["payload_json"]
        ) == kwargs["source_payload"]

        assert json.loads(
            experiment["champion_parameters_json"]
        ) == kwargs["champion_parameters"]

        assert json.loads(
            experiment["challenger_parameters_json"]
        ) == kwargs["challenger_parameters"]

        assert json.loads(
            experiment["execution_model_json"]
        ) == kwargs["execution_model"]

        assert json.loads(
            experiment["metrics_json"]
        ) == kwargs["metrics"]

        assert source["source_hash"] == (
            result["source_hash"]
        )

    finally:
        connection.close()


def test_decided_accepted_experiment_is_supported(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    kwargs["source_kind"] = (
        "completed_experiment"
    )

    kwargs["source_locator"] = (
        "experiment_history.json"
    )

    kwargs["lifecycle_status"] = "DECIDED"
    kwargs["decision"] = "ACCEPTED"

    kwargs["source_payload"] = {
        **kwargs["source_payload"],
        "status": "DECIDED",
        "decision": "ACCEPTED",
    }

    result = ingest_experiment_record(
        **kwargs
    )

    assert result["lifecycle_status"] == "DECIDED"
    assert result["decision"] == "ACCEPTED"


def test_stale_champion_experiment_supports_null_decision(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    kwargs["source_kind"] = (
        "completed_experiment"
    )

    kwargs["source_locator"] = (
        "experiment_history.json"
    )

    kwargs["lifecycle_status"] = (
        "STALE_CHAMPION"
    )

    kwargs["decision"] = None

    kwargs["source_payload"] = {
        **kwargs["source_payload"],
        "status": "STALE_CHAMPION",
        "decision": None,
    }

    result = ingest_experiment_record(
        **kwargs
    )

    assert result["lifecycle_status"] == (
        "STALE_CHAMPION"
    )

    assert result["decision"] is None


def test_payload_identity_mismatch_fails_closed(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    kwargs["test_id"] = "different-test-id"

    with pytest.raises(
        ExperimentDatabaseIngestionError
    ):
        ingest_experiment_record(
            **kwargs
        )

    connection = open_experiment_database(
        path,
        read_only=True,
    )

    try:
        assert connection.execute(
            "SELECT COUNT(*) FROM source_records"
        ).fetchone()[0] == 0

        assert connection.execute(
            "SELECT COUNT(*) FROM experiment_records"
        ).fetchone()[0] == 0

    finally:
        connection.close()


def test_invalid_source_kind_fails_closed(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    kwargs["source_kind"] = (
        "promotion_audit"
    )

    with pytest.raises(
        ExperimentDatabaseIngestionError
    ):
        ingest_experiment_record(
            **kwargs
        )


def test_invalid_lifecycle_status_fails_closed(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    kwargs["lifecycle_status"] = (
        "UNKNOWN_STATUS"
    )

    kwargs["source_payload"] = {
        **kwargs["source_payload"],
        "status": "UNKNOWN_STATUS",
    }

    with pytest.raises(
        ExperimentDatabaseIngestionError
    ):
        ingest_experiment_record(
            **kwargs
        )


def test_final_decision_requires_decided_status(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    kwargs["decision"] = "ACCEPTED"

    kwargs["source_payload"] = {
        **kwargs["source_payload"],
        "decision": "ACCEPTED",
    }

    with pytest.raises(
        ExperimentDatabaseIngestionError
    ):
        ingest_experiment_record(
            **kwargs
        )


def test_decided_requires_final_decision(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    kwargs["lifecycle_status"] = "DECIDED"

    kwargs["source_payload"] = {
        **kwargs["source_payload"],
        "status": "DECIDED",
    }

    with pytest.raises(
        ExperimentDatabaseIngestionError
    ):
        ingest_experiment_record(
            **kwargs
        )


def test_timezone_is_required_for_persisted_timestamps(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    kwargs["started_at"] = (
        "2026-09-29T01:02:03"
    )

    with pytest.raises(
        ExperimentDatabaseIngestionError
    ):
        ingest_experiment_record(
            **kwargs
        )


def test_duplicate_ingestion_is_idempotent_without_mutation(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    kwargs["imported_at"] = (
        "2026-09-29T01:00:00+00:00"
    )

    first = ingest_experiment_record(
        **kwargs
    )

    replay_kwargs = dict(
        kwargs
    )

    replay_kwargs["imported_at"] = (
        "2026-09-29T02:00:00+00:00"
    )

    replay = ingest_experiment_record(
        **replay_kwargs
    )

    assert (
        first["idempotent_replay"]
        is False
    )

    assert (
        first["source_record_inserted"]
        is True
    )

    assert (
        first["experiment_record_inserted"]
        is True
    )

    assert (
        replay["idempotent_replay"]
        is True
    )

    assert (
        replay["source_record_inserted"]
        is False
    )

    assert (
        replay["experiment_record_inserted"]
        is False
    )

    assert (
        replay["record_id"]
        == first["record_id"]
    )

    assert (
        replay["source_record_id"]
        == first["source_record_id"]
    )

    assert (
        replay["imported_at"]
        == first["imported_at"]
    )

    connection = open_experiment_database(
        path,
        read_only=True,
    )

    try:
        assert connection.execute(
            """
            SELECT COUNT(*)
            FROM source_records
            """
        ).fetchone()[0] == 1

        assert connection.execute(
            """
            SELECT COUNT(*)
            FROM experiment_records
            """
        ).fetchone()[0] == 1

    finally:
        connection.close()



def test_ingestion_module_is_append_only():
    module_path = (
        Path(__file__).resolve().parents[1]
        / "python"
        / "experiment_database_ingestion.py"
    )

    source = module_path.read_text(
        encoding="utf-8-sig"
    ).upper()

    forbidden_sql = (
        "UPDATE ",
        "DELETE ",
        "REPLACE ",
        "DROP TABLE",
        "ALTER TABLE",
    )

    for statement in forbidden_sql:
        assert statement not in source

def test_changed_payload_for_same_logical_source_is_new_revision(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    first_kwargs = base_kwargs(
        path
    )

    first_kwargs["imported_at"] = (
        "2026-09-29T03:00:00+00:00"
    )

    first = ingest_experiment_record(
        **first_kwargs
    )

    revised_kwargs = dict(
        first_kwargs
    )

    revised_payload = dict(
        first_kwargs[
            "source_payload"
        ]
    )

    revised_payload[
        "step7_revision_marker"
    ] = 2

    revised_kwargs[
        "source_payload"
    ] = revised_payload

    revised_kwargs["imported_at"] = (
        "2026-09-29T04:00:00+00:00"
    )

    revised = ingest_experiment_record(
        **revised_kwargs
    )

    assert (
        first["idempotent_replay"]
        is False
    )

    assert (
        revised["idempotent_replay"]
        is False
    )

    assert (
        revised["source_record_id"]
        != first["source_record_id"]
    )

    assert (
        revised["record_id"]
        != first["record_id"]
    )

    assert (
        revised["test_id"]
        == first["test_id"]
    )

    connection = open_experiment_database(
        path,
        read_only=True,
    )

    try:
        assert connection.execute(
            """
            SELECT COUNT(*)
            FROM source_records
            """
        ).fetchone()[0] == 2

        assert connection.execute(
            """
            SELECT COUNT(*)
            FROM experiment_records
            """
        ).fetchone()[0] == 2

        assert connection.execute(
            """
            SELECT COUNT(DISTINCT test_id)
            FROM experiment_records
            """
        ).fetchone()[0] == 1

    finally:
        connection.close()


def test_exact_replay_rejects_tampered_source_content(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    first = ingest_experiment_record(
        **kwargs
    )

    connection = open_experiment_database(
        path,
        read_only=False,
    )

    try:
        connection.execute(
            """
            UPDATE source_records
            SET payload_json = ?
            WHERE source_record_id = ?
            """,
            (
                '{"tampered":true}',
                first["source_record_id"],
            ),
        )

        connection.commit()

    finally:
        connection.close()

    with pytest.raises(
        ExperimentDatabaseIngestionError
    ):
        ingest_experiment_record(
            **kwargs
        )


def test_exact_replay_rejects_tampered_normalized_record(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    first = ingest_experiment_record(
        **kwargs
    )

    connection = open_experiment_database(
        path,
        read_only=False,
    )

    try:
        connection.execute(
            """
            UPDATE experiment_records
            SET lifecycle_status = ?
            WHERE record_id = ?
            """,
            (
                "TESTING",
                first["record_id"],
            ),
        )

        connection.commit()

    finally:
        connection.close()

    with pytest.raises(
        ExperimentDatabaseIngestionError
    ):
        ingest_experiment_record(
            **kwargs
        )


def test_exact_replay_rejects_partial_immutable_state(
    tmp_path,
):
    path = make_database(
        tmp_path
    )

    kwargs = base_kwargs(
        path
    )

    first = ingest_experiment_record(
        **kwargs
    )

    connection = open_experiment_database(
        path,
        read_only=False,
    )

    try:
        connection.execute(
            """
            DELETE FROM experiment_records
            WHERE record_id = ?
            """,
            (
                first["record_id"],
            ),
        )

        connection.commit()

    finally:
        connection.close()

    with pytest.raises(
        ExperimentDatabaseIngestionError
    ):
        ingest_experiment_record(
            **kwargs
        )

    connection = open_experiment_database(
        path,
        read_only=True,
    )

    try:
        assert connection.execute(
            """
            SELECT COUNT(*)
            FROM source_records
            """
        ).fetchone()[0] == 1

        assert connection.execute(
            """
            SELECT COUNT(*)
            FROM experiment_records
            """
        ).fetchone()[0] == 0

    finally:
        connection.close()
