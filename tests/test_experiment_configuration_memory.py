from __future__ import annotations

from pathlib import Path

import pytest

import python.experiment_configuration_memory as memory
from python.experiment_database_fingerprints import build_configuration_fingerprint


def _record(
    *,
    record_id: str,
    test_id: str,
    proposal_id: str,
    parameters: dict,
    execution_model: dict | None,
    decision: str = "REJECTED",
    lifecycle_status: str = "DECIDED",
    completed_at: str = "2026-09-27T08:00:00+00:00",
) -> dict:
    fingerprint = build_configuration_fingerprint(
        parameters=parameters,
        execution_model=execution_model,
    )
    return {
        "record_id": record_id,
        "test_id": test_id,
        "proposal_id": proposal_id,
        "champion_version": "strategy_14",
        "challenger_version": "strategy_14_candidate",
        "lifecycle_status": lifecycle_status,
        "decision": decision,
        "started_at": "2026-09-27T07:00:00+00:00",
        "completed_at": completed_at,
        "champion_parameters": {"score_threshold": 65},
        "challenger_parameters": dict(parameters),
        "execution_model": None if execution_model is None else dict(execution_model),
        "metrics": {"observations": 100},
        "fingerprints": {
            "challenger_configuration_fingerprint": fingerprint,
        },
    }


def _history() -> list[dict]:
    execution_v1 = {
        "version": "execution_v1",
        "default_network_fee_usd": 0.01,
        "default_slippage_pct": 0.005,
    }
    execution_v2 = {
        "version": "execution_v2",
        "default_network_fee_usd": 0.01,
        "default_slippage_pct": 0.005,
    }
    return [
        _record(
            record_id="experiment_a1",
            test_id="test_a",
            proposal_id="proposal_a",
            parameters={"score_threshold": 75},
            execution_model=execution_v1,
            completed_at="2026-09-26T04:00:00+00:00",
        ),
        _record(
            record_id="experiment_a2",
            test_id="test_a",
            proposal_id="proposal_a",
            parameters={"score_threshold": 75},
            execution_model=execution_v1,
            completed_at="2026-09-26T04:00:00+00:00",
        ),
        _record(
            record_id="experiment_b1",
            test_id="test_b",
            proposal_id="proposal_b",
            parameters={"score_threshold": 75},
            execution_model=execution_v1,
            completed_at="2026-09-27T08:00:00+00:00",
        ),
        _record(
            record_id="experiment_c1",
            test_id="test_c",
            proposal_id="proposal_c",
            parameters={"score_threshold": 75},
            execution_model=execution_v2,
            completed_at="2026-09-28T08:00:00+00:00",
        ),
    ]


def test_lookup_groups_revisions_and_unique_tests(monkeypatch):
    history = _history()
    monkeypatch.setattr(
        memory,
        "_all_historical_records",
        lambda *, database_path: list(history),
    )

    result = memory.lookup_historical_configuration(
        parameters={"score_threshold": 75},
        execution_model={
            "default_slippage_pct": 0.005,
            "version": "execution_v1",
            "default_network_fee_usd": 0.01,
        },
        database_path=Path("unused.sqlite3"),
    )

    assert result["tested_before"] is True
    assert result["immutable_revision_count"] == 3
    assert result["unique_test_count"] == 2
    assert result["test_ids"] == ["test_a", "test_b"]
    assert result["proposal_ids"] == ["proposal_a", "proposal_b"]
    assert result["decisions"] == ["REJECTED"]
    assert result["lifecycle_statuses"] == ["DECIDED"]
    assert result["latest_record"]["record_id"] == "experiment_b1"
    assert result["latest_test_id"] == "test_b"
    assert result["latest_decision"] == "REJECTED"
    assert len(result["tests"]) == 2
    assert result["tests"][0]["test_id"] == "test_a"
    assert result["tests"][0]["immutable_revision_count"] == 2
    assert result["tests"][1]["test_id"] == "test_b"
    assert result["tests"][1]["immutable_revision_count"] == 1
    assert [item["record_id"] for item in result["records"]] == [
        "experiment_a1",
        "experiment_a2",
        "experiment_b1",
    ]


def test_unknown_configuration_returns_not_tested(monkeypatch):
    monkeypatch.setattr(
        memory,
        "_all_historical_records",
        lambda *, database_path: _history(),
    )

    result = memory.lookup_historical_configuration(
        parameters={"score_threshold": 80},
        execution_model={
            "version": "execution_v1",
            "default_network_fee_usd": 0.01,
            "default_slippage_pct": 0.005,
        },
        database_path=Path("unused.sqlite3"),
    )

    assert result["tested_before"] is False
    assert result["immutable_revision_count"] == 0
    assert result["unique_test_count"] == 0
    assert result["test_ids"] == []
    assert result["proposal_ids"] == []
    assert result["decisions"] == []
    assert result["latest_record"] is None
    assert result["latest_test_id"] is None
    assert result["latest_decision"] is None
    assert result["tests"] == []
    assert result["records"] == []


def test_execution_model_is_part_of_configuration_identity(monkeypatch):
    history = _history()
    monkeypatch.setattr(
        memory,
        "_all_historical_records",
        lambda *, database_path: list(history),
    )

    v1 = memory.lookup_historical_configuration(
        parameters={"score_threshold": 75},
        execution_model={
            "version": "execution_v1",
            "default_network_fee_usd": 0.01,
            "default_slippage_pct": 0.005,
        },
        database_path=Path("unused.sqlite3"),
    )
    v2 = memory.lookup_historical_configuration(
        parameters={"score_threshold": 75},
        execution_model={
            "version": "execution_v2",
            "default_network_fee_usd": 0.01,
            "default_slippage_pct": 0.005,
        },
        database_path=Path("unused.sqlite3"),
    )

    assert v1["configuration_fingerprint"] != v2["configuration_fingerprint"]
    assert v1["immutable_revision_count"] == 3
    assert v2["immutable_revision_count"] == 1
    assert v2["test_ids"] == ["test_c"]


def test_lookup_by_fingerprint_matches_lookup_by_configuration(monkeypatch):
    history = _history()
    monkeypatch.setattr(
        memory,
        "_all_historical_records",
        lambda *, database_path: list(history),
    )

    expected = memory.lookup_historical_configuration(
        parameters={"score_threshold": 75},
        execution_model={
            "version": "execution_v1",
            "default_network_fee_usd": 0.01,
            "default_slippage_pct": 0.005,
        },
        database_path=Path("unused.sqlite3"),
    )
    actual = memory.lookup_configuration_fingerprint(
        expected["configuration_fingerprint"],
        database_path=Path("unused.sqlite3"),
    )

    assert actual == expected


def test_has_configuration_been_tested(monkeypatch):
    monkeypatch.setattr(
        memory,
        "_all_historical_records",
        lambda *, database_path: _history(),
    )

    assert memory.has_configuration_been_tested(
        parameters={"score_threshold": 75},
        execution_model={
            "version": "execution_v1",
            "default_network_fee_usd": 0.01,
            "default_slippage_pct": 0.005,
        },
        database_path=Path("unused.sqlite3"),
    )
    assert not memory.has_configuration_been_tested(
        parameters={"score_threshold": 99},
        execution_model={
            "version": "execution_v1",
            "default_network_fee_usd": 0.01,
            "default_slippage_pct": 0.005,
        },
        database_path=Path("unused.sqlite3"),
    )


def test_historical_fingerprint_mismatch_fails_closed(monkeypatch):
    history = _history()
    history[0]["fingerprints"]["challenger_configuration_fingerprint"] = "0" * 64
    monkeypatch.setattr(
        memory,
        "_all_historical_records",
        lambda *, database_path: history,
    )

    with pytest.raises(
        memory.ExperimentConfigurationMemoryError,
        match="fingerprint mismatch",
    ):
        memory.lookup_historical_configuration(
            parameters={"score_threshold": 75},
            execution_model={
                "version": "execution_v1",
                "default_network_fee_usd": 0.01,
                "default_slippage_pct": 0.005,
            },
            database_path=Path("unused.sqlite3"),
        )


@pytest.mark.parametrize(
    "fingerprint",
    [
        "",
        "abc",
        "G" * 64,
        "A" * 64,
        None,
    ],
)
def test_invalid_configuration_fingerprint_rejected(monkeypatch, fingerprint):
    monkeypatch.setattr(
        memory,
        "_all_historical_records",
        lambda *, database_path: _history(),
    )

    with pytest.raises(
        memory.ExperimentConfigurationMemoryError,
    ):
        memory.lookup_configuration_fingerprint(
            fingerprint,
            database_path=Path("unused.sqlite3"),
        )


def test_input_mapping_validation(monkeypatch):
    monkeypatch.setattr(
        memory,
        "_all_historical_records",
        lambda *, database_path: _history(),
    )

    with pytest.raises(
        memory.ExperimentConfigurationMemoryError,
        match="parameters",
    ):
        memory.lookup_historical_configuration(
            parameters=None,
            database_path=Path("unused.sqlite3"),
        )

    with pytest.raises(
        memory.ExperimentConfigurationMemoryError,
        match="execution_model",
    ):
        memory.lookup_historical_configuration(
            parameters={"score_threshold": 75},
            execution_model=["not", "a", "mapping"],
            database_path=Path("unused.sqlite3"),
        )


def test_result_explicitly_has_no_control_authority(monkeypatch):
    monkeypatch.setattr(
        memory,
        "_all_historical_records",
        lambda *, database_path: _history(),
    )

    result = memory.lookup_historical_configuration(
        parameters={"score_threshold": 75},
        execution_model={
            "version": "execution_v1",
            "default_network_fee_usd": 0.01,
            "default_slippage_pct": 0.005,
        },
        database_path=Path("unused.sqlite3"),
    )

    assert result["database_mutation"] is False
    assert result["champion_mutation"] is False
    assert result["automatic_promotion"] is False
    assert result["automatic_rollback"] is False
    assert result["real_money_execution"] is False

    assert memory.EXPERIMENT_CONFIGURATION_MEMORY_CAN_MUTATE_DATABASE is False
    assert memory.EXPERIMENT_CONFIGURATION_MEMORY_CAN_PROMOTE_CHAMPION is False
    assert memory.EXPERIMENT_CONFIGURATION_MEMORY_CAN_ROLLBACK_CHAMPION is False
    assert memory.EXPERIMENT_CONFIGURATION_MEMORY_CAN_EXECUTE_REAL_MONEY is False


def test_production_module_contains_only_read_sql():
    source = Path(memory.__file__).read_text(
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
