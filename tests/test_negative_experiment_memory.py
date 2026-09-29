from __future__ import annotations

from pathlib import Path

import pytest

import python.negative_experiment_memory as memory


FP_A = "a" * 64
FP_B = "b" * 64


def experiment(
    record_id: str,
    test_id: str,
    proposal_id: str,
    *,
    decision: str = "REJECTED",
    fingerprint: str = FP_A,
    source_kind: str = "completed_experiment",
) -> dict:
    return {
        "record_id": record_id,
        "test_id": test_id,
        "proposal_id": proposal_id,
        "champion_version": "strategy_14",
        "challenger_version": "strategy_14_candidate",
        "lifecycle_status": "DECIDED",
        "decision": decision,
        "source_record_id": "source_" + record_id,
        "source_kind": source_kind,
        "source_locator": "history.json",
        "source_hash": "c" * 64,
        "source_imported_at": "2026-09-28T00:00:00+00:00",
        "started_at": "2026-09-27T00:00:00+00:00",
        "completed_at": "2026-09-27T01:00:00+00:00",
        "metrics": {"sample": 1},
        "experiment_payload": {"decision": decision},
        "fingerprints": {
            "challenger_configuration_fingerprint": fingerprint,
        },
    }


def lifecycle(
    proposal_id: str,
    *,
    status: str,
    decision: str | None,
    has_experiment: bool,
    test_ids: list[str] | None = None,
) -> dict:
    return {
        "proposal_id": proposal_id,
        "proposal_status": status,
        "proposal_decision": decision,
        "has_experiment_evidence": has_experiment,
        "test_ids": test_ids or [],
        "promotion_evidence_present": False,
        "promotion_state": "NO_PROMOTION_EVIDENCE",
    }


def test_search_separates_tested_rejection_and_proposal_only(
    monkeypatch,
):
    lifecycles = [
        lifecycle(
            "proposal_tested",
            status="REJECTED",
            decision="REJECTED",
            has_experiment=True,
            test_ids=["test_1"],
        ),
        lifecycle(
            "proposal_archived",
            status="ARCHIVED_TEST",
            decision=None,
            has_experiment=False,
        ),
        lifecycle(
            "proposal_active",
            status="PROPOSED",
            decision=None,
            has_experiment=False,
        ),
    ]

    monkeypatch.setattr(
        memory,
        "search_proposal_experiment_lifecycles",
        lambda **kwargs: lifecycles,
    )

    monkeypatch.setattr(
        memory,
        "search_experiment_records",
        lambda **kwargs: (
            [
                experiment(
                    "record_1",
                    "test_1",
                    "proposal_tested",
                )
            ]
            if kwargs.get("proposal_id") == "proposal_tested"
            else []
        ),
    )

    result = memory.search_negative_experiment_memory(
        database_path=Path("ignored.sqlite3"),
        proposal_history_path=Path("proposals.json"),
        promotion_audit_path=Path("promotion.json"),
    )

    assert [item["classification"] for item in result] == [
        memory.PROPOSAL_ONLY_NEGATIVE,
        memory.TESTED_REJECTION,
    ]

    archived = result[0]
    tested = result[1]

    assert archived["tested"] is False
    assert archived["negative_experiment_evidence"] is False
    assert archived["immutable_experiment_revision_count"] == 0

    assert tested["tested"] is True
    assert tested["negative_experiment_evidence"] is True
    assert tested["immutable_experiment_revision_count"] == 1
    assert tested["test_ids"] == ["test_1"]


def test_classification_filter_returns_only_requested_kind(
    monkeypatch,
):
    monkeypatch.setattr(
        memory,
        "search_proposal_experiment_lifecycles",
        lambda **kwargs: [
            lifecycle(
                "proposal_archived",
                status="ARCHIVED_CONFIG_MISMATCH",
                decision=None,
                has_experiment=False,
            )
        ],
    )

    result = memory.search_negative_experiment_memory(
        classification=memory.PROPOSAL_ONLY_NEGATIVE,
    )

    assert len(result) == 1
    assert result[0]["classification"] == memory.PROPOSAL_ONLY_NEGATIVE


def test_invalid_classification_fails_closed():
    with pytest.raises(memory.NegativeExperimentMemoryError):
        memory.search_negative_experiment_memory(
            classification="FAILED",
        )


def test_tested_rejection_requires_rejected_decisions(
    monkeypatch,
):
    monkeypatch.setattr(
        memory,
        "search_proposal_experiment_lifecycles",
        lambda **kwargs: [
            lifecycle(
                "proposal_1",
                status="REJECTED",
                decision="REJECTED",
                has_experiment=True,
                test_ids=["test_1"],
            )
        ],
    )

    monkeypatch.setattr(
        memory,
        "search_experiment_records",
        lambda **kwargs: [
            experiment(
                "record_1",
                "test_1",
                "proposal_1",
                decision="ACCEPTED",
            )
        ],
    )

    with pytest.raises(memory.NegativeExperimentMemoryError):
        memory.search_negative_experiment_memory()


def test_tested_rejection_requires_decided_history(
    monkeypatch,
):
    record = experiment(
        "record_1",
        "test_1",
        "proposal_1",
    )
    record["lifecycle_status"] = "TESTING"

    monkeypatch.setattr(
        memory,
        "search_proposal_experiment_lifecycles",
        lambda **kwargs: [
            lifecycle(
                "proposal_1",
                status="REJECTED",
                decision="REJECTED",
                has_experiment=True,
                test_ids=["test_1"],
            )
        ],
    )

    monkeypatch.setattr(
        memory,
        "search_experiment_records",
        lambda **kwargs: [record],
    )

    with pytest.raises(memory.NegativeExperimentMemoryError):
        memory.search_negative_experiment_memory()


def test_rejected_test_lookup_preserves_immutable_revisions(
    monkeypatch,
):
    records = [
        experiment(
            "record_1",
            "test_1",
            "proposal_1",
            fingerprint=FP_A,
        ),
        experiment(
            "record_2",
            "test_1",
            "proposal_1",
            fingerprint=FP_B,
            source_kind="experiment_result",
        ),
    ]

    monkeypatch.setattr(
        memory,
        "search_experiment_records",
        lambda **kwargs: records,
    )

    result = memory.get_rejected_test_memory(
        "test_1",
    )

    assert result is not None
    assert result["classification"] == memory.TESTED_REJECTION
    assert result["immutable_experiment_revision_count"] == 2
    assert result["unique_test_count"] == 1
    assert result["unique_configuration_count"] == 2
    assert len(result["rejection_evidence"]) == 2


def test_non_rejected_test_is_not_negative_memory(
    monkeypatch,
):
    monkeypatch.setattr(
        memory,
        "search_experiment_records",
        lambda **kwargs: [
            experiment(
                "record_1",
                "test_1",
                "proposal_1",
                decision="ACCEPTED",
            )
        ],
    )

    assert memory.get_rejected_test_memory("test_1") is None


def test_mixed_test_decisions_fail_closed(
    monkeypatch,
):
    monkeypatch.setattr(
        memory,
        "search_experiment_records",
        lambda **kwargs: [
            experiment(
                "record_1",
                "test_1",
                "proposal_1",
                decision="REJECTED",
            ),
            experiment(
                "record_2",
                "test_1",
                "proposal_1",
                decision="ACCEPTED",
            ),
        ],
    )

    with pytest.raises(memory.NegativeExperimentMemoryError):
        memory.get_rejected_test_memory("test_1")


def test_rejected_configuration_lookup_groups_history(
    monkeypatch,
):
    monkeypatch.setattr(
        memory,
        "_all_experiment_records",
        lambda database_path: [
            experiment(
                "record_1",
                "test_1",
                "proposal_1",
                fingerprint=FP_A,
            ),
            experiment(
                "record_2",
                "test_2",
                "proposal_2",
                fingerprint=FP_A,
            ),
            experiment(
                "record_3",
                "test_3",
                "proposal_3",
                fingerprint=FP_B,
            ),
        ],
    )

    result = memory.lookup_rejected_configuration_memory(
        FP_A,
    )

    assert result["rejected_before"] is True
    assert result["immutable_experiment_revision_count"] == 2
    assert result["unique_test_count"] == 2
    assert result["proposal_ids"] == [
        "proposal_1",
        "proposal_2",
    ]


def test_unknown_configuration_returns_not_rejected(
    monkeypatch,
):
    monkeypatch.setattr(
        memory,
        "_all_experiment_records",
        lambda database_path: [],
    )

    result = memory.lookup_rejected_configuration_memory(
        FP_A,
    )

    assert result["rejected_before"] is False
    assert result["immutable_experiment_revision_count"] == 0
    assert result["test_ids"] == []


def test_mixed_configuration_outcomes_fail_closed(
    monkeypatch,
):
    monkeypatch.setattr(
        memory,
        "_all_experiment_records",
        lambda database_path: [
            experiment(
                "record_1",
                "test_1",
                "proposal_1",
                decision="REJECTED",
                fingerprint=FP_A,
            ),
            experiment(
                "record_2",
                "test_2",
                "proposal_2",
                decision="ACCEPTED",
                fingerprint=FP_A,
            ),
        ],
    )

    with pytest.raises(memory.NegativeExperimentMemoryError):
        memory.lookup_rejected_configuration_memory(FP_A)


@pytest.mark.parametrize(
    "fingerprint",
    [
        "",
        "A" * 64,
        "not-a-fingerprint",
    ],
)
def test_invalid_configuration_fingerprint_fails_closed(
    fingerprint,
):
    with pytest.raises(memory.NegativeExperimentMemoryError):
        memory.lookup_rejected_configuration_memory(
            fingerprint,
        )


def test_summary_keeps_tested_and_proposal_only_counts_separate(
    monkeypatch,
):
    monkeypatch.setattr(
        memory,
        "search_negative_experiment_memory",
        lambda **kwargs: [
            {
                "classification": memory.TESTED_REJECTION,
                "proposal_id": "proposal_tested",
                "immutable_experiment_revision_count": 2,
                "test_ids": ["test_1"],
                "challenger_configuration_fingerprints": [FP_A],
            },
            {
                "classification": memory.PROPOSAL_ONLY_NEGATIVE,
                "proposal_id": "proposal_archived",
                "immutable_experiment_revision_count": 0,
                "test_ids": [],
                "challenger_configuration_fingerprints": [],
            },
        ],
    )

    result = memory.summarize_negative_experiment_memory()

    assert result["negative_memory_count"] == 2
    assert result["tested_rejection_count"] == 1
    assert result["proposal_only_negative_count"] == 1
    assert result["immutable_rejected_revision_count"] == 2
    assert result["unique_rejected_test_count"] == 1
    assert result["rejected_configuration_count"] == 1


@pytest.mark.parametrize(
    "limit",
    [
        True,
        0,
        101,
        "100",
    ],
)
def test_invalid_record_limit_fails_closed(
    limit,
):
    with pytest.raises(memory.NegativeExperimentMemoryError):
        memory.get_rejected_test_memory(
            "test_1",
            record_limit=limit,
        )


def test_negative_memory_has_no_control_authority():
    assert memory.DATABASE_CONTROL_AUTHORITY is False
    assert memory.AUTOMATIC_CHAMPION_PROMOTION_ALLOWED is False
    assert memory.UNATTENDED_PROMOTION_ALLOWED is False
    assert memory.AUTOMATIC_ROLLBACK_ALLOWED is False
    assert memory.REAL_MONEY_EXECUTION_ALLOWED is False
