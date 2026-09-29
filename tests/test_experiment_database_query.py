from __future__ import annotations

from pathlib import Path

import pytest

from python.experiment_database import initialize_experiment_database
from python.experiment_database_ingestion import ingest_experiment_record
from python.experiment_database_query import (
    EXPERIMENT_DATABASE_QUERY_VERSION,
    ExperimentDatabaseQueryError,
    get_experiment_record,
    get_experiment_revisions,
    search_experiment_records,
    summarize_experiment_database,
)


def _payload(
    *,
    test_id: str,
    proposal_id: str,
    challenger_score: int,
    marker: str,
) -> dict:
    return {
        "test_id": test_id,
        "proposal_id": proposal_id,
        "status": "DECIDED",
        "decision": "REJECTED",
        "champion_version": "strategy_14",
        "challenger_version": "strategy_14_candidate",
        "champion_parameters": {
            "score_threshold": 65,
        },
        "challenger_parameters": {
            "score_threshold": challenger_score,
        },
        "started_at": "2026-09-27T07:42:28+00:00",
        "completed_at": "2026-09-27T08:42:28+00:00",
        "marker": marker,
    }


def _ingest(
    database_path: Path,
    *,
    source_kind: str,
    source_locator: str,
    test_id: str,
    proposal_id: str,
    challenger_score: int,
    marker: str,
    imported_at: str,
) -> dict:
    payload = _payload(
        test_id=test_id,
        proposal_id=proposal_id,
        challenger_score=challenger_score,
        marker=marker,
    )

    return ingest_experiment_record(
        database_path=database_path,
        source_kind=source_kind,
        source_locator=source_locator,
        source_record_key=test_id,
        source_payload=payload,
        test_id=test_id,
        proposal_id=proposal_id,
        champion_version="strategy_14",
        challenger_version="strategy_14_candidate",
        lifecycle_status="DECIDED",
        decision="REJECTED",
        started_at="2026-09-27T07:42:28+00:00",
        completed_at="2026-09-27T08:42:28+00:00",
        champion_parameters={
            "score_threshold": 65,
        },
        challenger_parameters={
            "score_threshold": challenger_score,
        },
        execution_model={
            "version": "execution_v1",
        },
        metrics={
            "observations": 100,
        },
        imported_at=imported_at,
    )


@pytest.fixture
def populated_database(tmp_path: Path) -> tuple[Path, list[dict]]:
    database_path = tmp_path / "experiment_database.sqlite3"
    initialize_experiment_database(database_path)

    results = [
        _ingest(
            database_path,
            source_kind="completed_experiment",
            source_locator="experiment_history.json",
            test_id="test_alpha",
            proposal_id="proposal_alpha",
            challenger_score=75,
            marker="history-alpha",
            imported_at="2026-09-27T09:00:00+00:00",
        ),
        _ingest(
            database_path,
            source_kind="experiment_result",
            source_locator="challenger_test_results/test_alpha_result.json",
            test_id="test_alpha",
            proposal_id="proposal_alpha",
            challenger_score=75,
            marker="result-alpha",
            imported_at="2026-09-27T10:00:00+00:00",
        ),
        _ingest(
            database_path,
            source_kind="experiment_result",
            source_locator="challenger_test_results/test_beta_result.json",
            test_id="test_beta",
            proposal_id="proposal_beta",
            challenger_score=80,
            marker="result-beta",
            imported_at="2026-09-28T10:00:00+00:00",
        ),
    ]

    return database_path, results


def test_get_experiment_record_returns_parsed_record_and_fingerprints(
    populated_database,
):
    database_path, results = populated_database

    record = get_experiment_record(
        results[0]["record_id"],
        database_path=database_path,
    )

    assert record is not None
    assert record["record_id"] == results[0]["record_id"]
    assert record["test_id"] == "test_alpha"
    assert record["champion_parameters"] == {
        "score_threshold": 65,
    }
    assert record["challenger_parameters"] == {
        "score_threshold": 75,
    }
    assert record["source_payload"]["marker"] == "history-alpha"
    assert len(
        record["fingerprints"][
            "challenger_configuration_fingerprint"
        ]
    ) == 64


def test_get_experiment_record_returns_none_for_unknown_record(
    populated_database,
):
    database_path, _ = populated_database

    assert (
        get_experiment_record(
            "experiment_missing",
            database_path=database_path,
        )
        is None
    )


def test_search_filters_by_test_id_and_preserves_multiple_revisions(
    populated_database,
):
    database_path, _ = populated_database

    records = search_experiment_records(
        database_path=database_path,
        test_id="test_alpha",
        include_fingerprints=False,
    )

    assert len(records) == 2
    assert {
        record["source_kind"]
        for record in records
    } == {
        "completed_experiment",
        "experiment_result",
    }


def test_search_combines_filters(
    populated_database,
):
    database_path, _ = populated_database

    records = search_experiment_records(
        database_path=database_path,
        proposal_id="proposal_alpha",
        source_kind="experiment_result",
        lifecycle_status="DECIDED",
        decision="REJECTED",
        include_fingerprints=False,
    )

    assert len(records) == 1
    assert records[0]["test_id"] == "test_alpha"
    assert records[0]["source_kind"] == "experiment_result"


def test_get_experiment_revisions_is_deterministic_and_bounded(
    populated_database,
):
    database_path, _ = populated_database

    first = get_experiment_revisions(
        "test_alpha",
        database_path=database_path,
        include_fingerprints=False,
        limit=1,
    )

    second = get_experiment_revisions(
        "test_alpha",
        database_path=database_path,
        include_fingerprints=False,
        limit=1,
    )

    assert len(first) == 1
    assert first == second


def test_search_rejects_invalid_limits_and_empty_filters(
    populated_database,
):
    database_path, _ = populated_database

    with pytest.raises(
        ExperimentDatabaseQueryError
    ):
        search_experiment_records(
            database_path=database_path,
            limit=0,
        )

    with pytest.raises(
        ExperimentDatabaseQueryError
    ):
        search_experiment_records(
            database_path=database_path,
            limit=501,
        )

    with pytest.raises(
        ExperimentDatabaseQueryError
    ):
        search_experiment_records(
            database_path=database_path,
            test_id="   ",
        )


def test_summary_reports_database_history_without_mutation(
    populated_database,
):
    database_path, _ = populated_database

    summary = summarize_experiment_database(
        database_path=database_path,
    )

    assert summary["query_version"] == (
        EXPERIMENT_DATABASE_QUERY_VERSION
    )
    assert summary["source_records"] == 3
    assert summary["experiment_records"] == 3
    assert summary["unique_test_ids"] == 2
    assert summary["source_kinds"] == {
        "completed_experiment": 1,
        "experiment_result": 2,
    }
    assert summary["lifecycle_statuses"] == {
        "DECIDED": 3,
    }
    assert summary["decisions"] == {
        "REJECTED": 3,
    }
    assert summary["database_integrity"] == "ok"
    assert summary["foreign_key_violations"] == 0
    assert summary["database_mutation_performed"] is False


def test_query_functions_leave_database_bytes_unchanged(
    populated_database,
):
    database_path, results = populated_database
    before = database_path.read_bytes()

    search_experiment_records(
        database_path=database_path,
    )
    get_experiment_record(
        results[0]["record_id"],
        database_path=database_path,
    )
    get_experiment_revisions(
        "test_alpha",
        database_path=database_path,
    )
    summarize_experiment_database(
        database_path=database_path,
    )

    assert database_path.read_bytes() == before
    assert not Path(
        str(database_path) + "-journal"
    ).exists()
    assert not Path(
        str(database_path) + "-wal"
    ).exists()
    assert not Path(
        str(database_path) + "-shm"
    ).exists()


def test_query_module_contains_no_mutation_sql():
    path = (
        Path(__file__).parents[1]
        / "python"
        / "experiment_database_query.py"
    )
    source = path.read_text(
        encoding="utf-8-sig"
    ).upper()

    for forbidden in (
        "INSERT ",
        "UPDATE ",
        "DELETE ",
        "REPLACE ",
        "DROP TABLE",
        "ALTER TABLE",
    ):
        assert forbidden not in source
