from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from python.experiment_database import (
    open_experiment_database,
)
from python.experiment_database_backfill import (
    EXPERIMENT_DATABASE_BACKFILL_VERSION,
    ExperimentDatabaseBackfillError,
    backfill_experiment_history,
)


def write_json(
    path: Path,
    value,
):
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            value,
            indent=2,
        ),
        encoding="utf-8",
    )


def file_hash(
    path: Path,
):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def completed_record():
    return {
        "result_version": 1,
        "test_id": "challenger_test_history",
        "proposal_id": "proposal_history",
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
        },
        "status": "DECIDED",
        "decision": "REJECTED",
        "started_at": "2026-09-26T01:00:00+00:00",
        "completed_at": "2026-09-26T02:00:00+00:00",
        "observations": 100,
        "agreements": 80,
        "differences": 20,
    }


def result_record():
    return {
        "result_version": 1,
        "test_id": "challenger_test_history",
        "proposal_id": "proposal_history",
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
        },
        "status": "EVALUATION_READY",
        "decision": "PENDING",
        "draining": {
            "started_at": "2026-09-26T01:30:00+00:00",
            "completed_at": "2026-09-26T01:55:00+00:00",
        },
        "observations": 100,
        "agreements": 80,
        "differences": 20,
    }


def active_record():
    return {
        "test_id": "challenger_test_active",
        "proposal_id": "proposal_active",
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
        },
        "status": "TESTING",
        "started_at": "2026-09-29T01:00:00+00:00",
        "observations": 45,
        "agreements": 35,
        "differences": 10,
        "champion_passes": 12,
        "challenger_passes": 5,
        "minimum_observations": 100,
        "ready_for_evaluation": False,
    }


def create_sources(
    root: Path,
):
    history = (
        root
        / "experiment_history.json"
    )

    result = (
        root
        / "challenger_test_results"
        / "challenger_test_history_result.json"
    )

    active = (
        root
        / "challenger_test_state.json"
    )

    write_json(
        history,
        [completed_record()],
    )

    write_json(
        result,
        result_record(),
    )

    write_json(
        active,
        active_record(),
    )

    return (
        history,
        result,
        active,
    )


def test_backfill_imports_all_experiment_sources(
    tmp_path,
):
    sources = (
        tmp_path
        / "sources"
    )

    database = (
        tmp_path
        / "experiment_database.sqlite3"
    )

    create_sources(
        sources
    )

    result = backfill_experiment_history(
        database_path=database,
        source_data_dir=sources,
    )

    assert result["backfill_version"] == (
        EXPERIMENT_DATABASE_BACKFILL_VERSION
    )

    assert result["completed_experiment_records"] == 1
    assert result["experiment_result_records"] == 1
    assert result["active_challenger_records"] == 1
    assert result["total_experiment_records"] == 3
    assert result["source_files"] == 3
    assert result["database_integrity"] == "ok"
    assert result["foreign_key_violations"] == 0
    assert result["source_histories_modified"] is False
    assert result["source_histories_authoritative"] is True
    assert result["champion_mutation_performed"] is False

    connection = open_experiment_database(
        database,
        read_only=True,
    )

    try:
        assert connection.execute(
            "SELECT COUNT(*) FROM source_records"
        ).fetchone()[0] == 3

        assert connection.execute(
            "SELECT COUNT(*) FROM experiment_records"
        ).fetchone()[0] == 3

    finally:
        connection.close()


def test_same_test_can_exist_as_history_and_result(
    tmp_path,
):
    sources = (
        tmp_path
        / "sources"
    )

    database = (
        tmp_path
        / "experiment_database.sqlite3"
    )

    write_json(
        sources
        / "experiment_history.json",
        [completed_record()],
    )

    write_json(
        sources
        / "challenger_test_results"
        / "challenger_test_history_result.json",
        result_record(),
    )

    result = backfill_experiment_history(
        database_path=database,
        source_data_dir=sources,
    )

    assert result["total_experiment_records"] == 2

    connection = open_experiment_database(
        database,
        read_only=True,
    )

    try:
        rows = connection.execute(
            """
            SELECT
                source_kind,
                source_locator,
                test_id
            FROM experiment_records
            JOIN source_records
                USING (source_record_id)
            ORDER BY source_kind
            """
        ).fetchall()

        assert len(rows) == 2

        assert {
            row["source_kind"]
            for row in rows
        } == {
            "completed_experiment",
            "experiment_result",
        }

        assert {
            row["test_id"]
            for row in rows
        } == {
            "challenger_test_history",
        }

    finally:
        connection.close()


def test_source_files_are_byte_for_byte_unchanged(
    tmp_path,
):
    sources = (
        tmp_path
        / "sources"
    )

    database = (
        tmp_path
        / "experiment_database.sqlite3"
    )

    paths = create_sources(
        sources
    )

    before = {
        path: file_hash(path)
        for path in paths
    }

    backfill_experiment_history(
        database_path=database,
        source_data_dir=sources,
    )

    after = {
        path: file_hash(path)
        for path in paths
    }

    assert before == after


def test_source_locators_are_preserved(
    tmp_path,
):
    sources = (
        tmp_path
        / "sources"
    )

    database = (
        tmp_path
        / "experiment_database.sqlite3"
    )

    create_sources(
        sources
    )

    backfill_experiment_history(
        database_path=database,
        source_data_dir=sources,
    )

    connection = open_experiment_database(
        database,
        read_only=True,
    )

    try:
        rows = connection.execute(
            """
            SELECT source_locator
            FROM source_records
            ORDER BY source_locator
            """
        ).fetchall()

        locators = {
            row["source_locator"]
            for row in rows
        }

        assert locators == {
            "experiment_history.json",
            "challenger_test_state.json",
            (
                "challenger_test_results/"
                "challenger_test_history_result.json"
            ),
        }

    finally:
        connection.close()


def test_existing_database_is_never_overwritten(
    tmp_path,
):
    sources = (
        tmp_path
        / "sources"
    )

    database = (
        tmp_path
        / "experiment_database.sqlite3"
    )

    create_sources(
        sources
    )

    database.write_bytes(
        b"existing-database"
    )

    before = database.read_bytes()

    with pytest.raises(
        ExperimentDatabaseBackfillError
    ):
        backfill_experiment_history(
            database_path=database,
            source_data_dir=sources,
        )

    assert database.read_bytes() == before


def test_malformed_history_fails_without_installing_database(
    tmp_path,
):
    sources = (
        tmp_path
        / "sources"
    )

    database = (
        tmp_path
        / "experiment_database.sqlite3"
    )

    malformed = completed_record()
    malformed.pop(
        "champion_version"
    )

    write_json(
        sources
        / "experiment_history.json",
        [malformed],
    )

    with pytest.raises(
        ExperimentDatabaseBackfillError
    ):
        backfill_experiment_history(
            database_path=database,
            source_data_dir=sources,
        )

    assert not database.exists()

    leftovers = list(
        database.parent.glob(
            ".experiment_database.sqlite3.backfill-*"
        )
    )

    assert leftovers == []


def test_invalid_json_fails_without_installing_database(
    tmp_path,
):
    sources = (
        tmp_path
        / "sources"
    )

    sources.mkdir(
        parents=True,
    )

    history = (
        sources
        / "experiment_history.json"
    )

    history.write_text(
        "{invalid-json",
        encoding="utf-8",
    )

    database = (
        tmp_path
        / "experiment_database.sqlite3"
    )

    with pytest.raises(
        ExperimentDatabaseBackfillError
    ):
        backfill_experiment_history(
            database_path=database,
            source_data_dir=sources,
        )

    assert not database.exists()


def test_no_sources_fails_closed(
    tmp_path,
):
    sources = (
        tmp_path
        / "sources"
    )

    sources.mkdir()

    database = (
        tmp_path
        / "experiment_database.sqlite3"
    )

    with pytest.raises(
        ExperimentDatabaseBackfillError
    ):
        backfill_experiment_history(
            database_path=database,
            source_data_dir=sources,
        )

    assert not database.exists()
