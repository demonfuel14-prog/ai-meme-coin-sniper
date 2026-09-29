from __future__ import annotations

from pathlib import Path

import pytest

import python.experiment_configuration_relationships as relationships


FP_A = "a" * 64
FP_B = "b" * 64


def record(
    record_id: str,
    test_id: str,
    *,
    champion: str = "strategy_14",
    challenger: str = "strategy_14_candidate",
    proposal_id: str = "proposal_1",
    config_fp: str = FP_A,
    started_at: str = "2026-09-27T00:00:00+00:00",
    completed_at: str | None = "2026-09-27T01:00:00+00:00",
    source_kind: str = "completed_experiment",
) -> dict:
    return {
        "record_id": record_id,
        "test_id": test_id,
        "proposal_id": proposal_id,
        "champion_version": champion,
        "challenger_version": challenger,
        "lifecycle_status": "DECIDED",
        "decision": "REJECTED",
        "source_kind": source_kind,
        "started_at": started_at,
        "completed_at": completed_at,
        "source_imported_at": "2026-09-28T00:00:00+00:00",
        "fingerprints": {
            "challenger_configuration_fingerprint": config_fp,
        },
    }


def test_relationship_id_is_deterministic():
    first = relationships.build_champion_challenger_relationship_id(
        champion_version="strategy_14",
        challenger_version="strategy_14_candidate",
    )
    second = relationships.build_champion_challenger_relationship_id(
        champion_version="strategy_14",
        challenger_version="strategy_14_candidate",
    )
    other = relationships.build_champion_challenger_relationship_id(
        champion_version="strategy_15",
        challenger_version="strategy_15_candidate",
    )

    assert first == second
    assert first.startswith("relationship_")
    assert other != first


@pytest.mark.parametrize(
    ("champion", "challenger"),
    [
        ("", "strategy_14_candidate"),
        ("strategy_14", ""),
        ("   ", "strategy_14_candidate"),
        ("strategy_14", "   "),
    ],
)
def test_relationship_id_rejects_blank_versions(
    champion,
    challenger,
):
    with pytest.raises(
        relationships.ChampionChallengerRelationshipError
    ):
        relationships.build_champion_challenger_relationship_id(
            champion_version=champion,
            challenger_version=challenger,
        )


def test_exact_lookup_returns_none_without_evidence(
    monkeypatch,
):
    monkeypatch.setattr(
        relationships,
        "search_experiment_records",
        lambda **kwargs: [],
    )

    result = relationships.get_champion_challenger_relationship(
        champion_version="strategy_14",
        challenger_version="strategy_14_candidate",
        database_path=Path("ignored.sqlite3"),
    )

    assert result is None


def test_exact_lookup_preserves_history_dimensions(
    monkeypatch,
):
    rows = [
        record(
            "experiment_a",
            "test_1",
        ),
        record(
            "experiment_b",
            "test_1",
            source_kind="experiment_result",
        ),
        record(
            "experiment_c",
            "test_2",
            proposal_id="proposal_2",
            config_fp=FP_B,
            started_at="2026-09-28T00:00:00+00:00",
            completed_at=None,
            source_kind="active_challenger_state",
        ),
    ]

    monkeypatch.setattr(
        relationships,
        "search_experiment_records",
        lambda **kwargs: list(rows),
    )

    result = relationships.get_champion_challenger_relationship(
        champion_version="strategy_14",
        challenger_version="strategy_14_candidate",
    )

    assert result["immutable_revision_count"] == 3
    assert result["unique_test_count"] == 2
    assert result["unique_proposal_count"] == 2
    assert result["unique_configuration_count"] == 2
    assert result["test_ids"] == [
        "test_1",
        "test_2",
    ]
    assert result["proposal_ids"] == [
        "proposal_1",
        "proposal_2",
    ]
    assert result["decisions"] == [
        "REJECTED",
    ]
    assert result[
        "challenger_configuration_fingerprints"
    ] == [
        FP_A,
        FP_B,
    ]
    assert result["latest_test_id"] == "test_2"


def test_search_groups_version_relationships(
    monkeypatch,
):
    rows = [
        record(
            "experiment_a",
            "test_1",
        ),
        record(
            "experiment_b",
            "test_2",
            champion="strategy_15",
            challenger="strategy_15_candidate",
            proposal_id="proposal_2",
            config_fp=FP_B,
        ),
    ]

    monkeypatch.setattr(
        relationships,
        "search_experiment_records",
        lambda **kwargs: list(rows),
    )

    result = (
        relationships
        .search_champion_challenger_relationships()
    )

    pairs = {
        (
            item["champion_version"],
            item["challenger_version"],
        )
        for item in result
    }

    assert pairs == {
        (
            "strategy_14",
            "strategy_14_candidate",
        ),
        (
            "strategy_15",
            "strategy_15_candidate",
        ),
    }


def test_summary_counts_grouped_history(
    monkeypatch,
):
    rows = [
        record(
            "experiment_a",
            "test_1",
        ),
        record(
            "experiment_b",
            "test_2",
            proposal_id="proposal_2",
            config_fp=FP_B,
        ),
    ]

    monkeypatch.setattr(
        relationships,
        "search_experiment_records",
        lambda **kwargs: list(rows),
    )

    result = (
        relationships
        .summarize_champion_challenger_relationships()
    )

    assert result["relationship_count"] == 1
    assert result["immutable_revision_count"] == 2
    assert result["unique_test_ids"] == [
        "test_1",
        "test_2",
    ]
    assert result["unique_proposal_ids"] == [
        "proposal_1",
        "proposal_2",
    ]


def test_invalid_configuration_fingerprint_fails_closed(
    monkeypatch,
):
    bad = record(
        "experiment_bad",
        "test_bad",
        config_fp="not-a-sha256",
    )

    monkeypatch.setattr(
        relationships,
        "search_experiment_records",
        lambda **kwargs: [bad],
    )

    with pytest.raises(
        relationships.ChampionChallengerRelationshipError
    ):
        relationships.get_champion_challenger_relationship(
            champion_version="strategy_14",
            challenger_version="strategy_14_candidate",
        )


def test_relationship_layer_has_no_control_authority():
    assert relationships.DATABASE_CONTROL_AUTHORITY is False
    assert (
        relationships.AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        is False
    )
    assert relationships.AUTOMATIC_ROLLBACK_ALLOWED is False
    assert relationships.REAL_MONEY_EXECUTION_ALLOWED is False
