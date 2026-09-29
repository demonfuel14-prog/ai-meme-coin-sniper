from __future__ import annotations

import json
from pathlib import Path

import pytest

import python.experiment_lifecycle_linkage as linkage


def write_json(path: Path, payload) -> Path:
    path.write_text(
        json.dumps(payload),
        encoding="utf-8",
    )
    return path


def proposal(
    proposal_id: str = "proposal_1",
    *,
    status: str = "REJECTED",
    decision: str | None = "REJECTED",
    test_id: str | None = "test_1",
) -> dict:
    record = {
        "proposal_id": proposal_id,
        "status": status,
        "champion_version": "strategy_14",
        "proposed_challenger_version": "strategy_14_candidate",
        "created_at": "2026-09-26T03:57:10+00:00",
    }
    if decision is not None:
        record["decision"] = decision
    if test_id is not None:
        record["test_id"] = test_id
    return record


def experiment(
    record_id: str = "experiment_1",
    *,
    proposal_id: str = "proposal_1",
    test_id: str = "test_1",
    decision: str = "REJECTED",
) -> dict:
    return {
        "record_id": record_id,
        "proposal_id": proposal_id,
        "test_id": test_id,
        "champion_version": "strategy_14",
        "challenger_version": "strategy_14_candidate",
        "lifecycle_status": "DECIDED",
        "decision": decision,
        "source_kind": "completed_experiment",
        "started_at": "2026-09-26T04:00:00+00:00",
        "completed_at": "2026-09-26T05:00:00+00:00",
        "source_imported_at": None,
        "fingerprints": {
            "challenger_configuration_fingerprint": "a" * 64,
        },
    }


def test_link_id_is_deterministic():
    first = linkage.build_lifecycle_link_id("proposal_1")
    second = linkage.build_lifecycle_link_id("proposal_1")
    other = linkage.build_lifecycle_link_id("proposal_2")

    assert first == second
    assert first.startswith("lifecycle_")
    assert other != first


@pytest.mark.parametrize("value", ["", "   ", None, 123])
def test_link_id_rejects_invalid_proposal_id(value):
    with pytest.raises(linkage.ExperimentLifecycleLinkageError):
        linkage.build_lifecycle_link_id(value)


def test_exact_lookup_returns_none_for_unknown_proposal(
    tmp_path,
    monkeypatch,
):
    proposals = write_json(
        tmp_path / "proposals.json",
        [proposal()],
    )
    promotions = tmp_path / "missing_promotions.json"

    monkeypatch.setattr(
        linkage,
        "search_experiment_records",
        lambda **kwargs: [],
    )

    assert (
        linkage.get_proposal_experiment_lifecycle(
            "proposal_missing",
            proposal_history_path=proposals,
            promotion_audit_path=promotions,
        )
        is None
    )


def test_rejected_proposal_links_experiment_without_promotion(
    tmp_path,
    monkeypatch,
):
    proposals = write_json(
        tmp_path / "proposals.json",
        [proposal()],
    )
    promotions = tmp_path / "missing_promotions.json"

    monkeypatch.setattr(
        linkage,
        "search_experiment_records",
        lambda **kwargs: [experiment()],
    )

    result = linkage.get_proposal_experiment_lifecycle(
        "proposal_1",
        proposal_history_path=proposals,
        promotion_audit_path=promotions,
    )

    assert result is not None
    assert result["proposal_status"] == "REJECTED"
    assert result["proposal_decision"] == "REJECTED"
    assert result["has_experiment_evidence"] is True
    assert result["immutable_experiment_revision_count"] == 1
    assert result["unique_test_count"] == 1
    assert result["test_ids"] == ["test_1"]
    assert result["experiment_decisions"] == ["REJECTED"]
    assert result["promotion_evidence_present"] is False
    assert result["promotion_record_count"] == 0
    assert result["promotion_state"] == "NO_PROMOTION_EVIDENCE"
    assert result["latest_promotion_record"] is None


def test_proposal_without_experiment_is_preserved(
    tmp_path,
    monkeypatch,
):
    proposals = write_json(
        tmp_path / "proposals.json",
        [
            proposal(
                status="PROPOSED",
                decision=None,
                test_id=None,
            )
        ],
    )

    monkeypatch.setattr(
        linkage,
        "search_experiment_records",
        lambda **kwargs: [],
    )

    result = linkage.get_proposal_experiment_lifecycle(
        "proposal_1",
        proposal_history_path=proposals,
        promotion_audit_path=tmp_path / "missing.json",
    )

    assert result is not None
    assert result["proposal_status"] == "PROPOSED"
    assert result["has_experiment_evidence"] is False
    assert result["immutable_experiment_revision_count"] == 0
    assert result["unique_test_count"] == 0
    assert result["promotion_state"] == "NO_PROMOTION_EVIDENCE"


def test_promotion_evidence_is_attached_only_when_present(
    tmp_path,
    monkeypatch,
):
    proposals = write_json(
        tmp_path / "proposals.json",
        [proposal()],
    )
    promotions = write_json(
        tmp_path / "promotions.json",
        [
            {
                "proposal_id": "proposal_1",
                "promotion_id": "promotion_1",
                "created_at": "2026-09-27T00:00:00+00:00",
            }
        ],
    )

    monkeypatch.setattr(
        linkage,
        "search_experiment_records",
        lambda **kwargs: [experiment()],
    )

    result = linkage.get_proposal_experiment_lifecycle(
        "proposal_1",
        proposal_history_path=proposals,
        promotion_audit_path=promotions,
    )

    assert result is not None
    assert result["promotion_evidence_present"] is True
    assert result["promotion_record_count"] == 1
    assert result["promotion_state"] == "EVIDENCE_PRESENT"
    assert (
        result["latest_promotion_record"]["promotion_id"]
        == "promotion_1"
    )


def test_duplicate_authoritative_proposal_fails_closed(
    tmp_path,
):
    proposals = write_json(
        tmp_path / "proposals.json",
        [proposal(), proposal()],
    )

    with pytest.raises(linkage.ExperimentLifecycleLinkageError):
        linkage.get_proposal_experiment_lifecycle(
            "proposal_1",
            proposal_history_path=proposals,
            promotion_audit_path=tmp_path / "missing.json",
        )


def test_mismatched_test_binding_fails_closed(
    tmp_path,
    monkeypatch,
):
    proposals = write_json(
        tmp_path / "proposals.json",
        [proposal()],
    )

    monkeypatch.setattr(
        linkage,
        "search_experiment_records",
        lambda **kwargs: [
            experiment(test_id="different_test")
        ],
    )

    with pytest.raises(linkage.ExperimentLifecycleLinkageError):
        linkage.get_proposal_experiment_lifecycle(
            "proposal_1",
            proposal_history_path=proposals,
            promotion_audit_path=tmp_path / "missing.json",
        )


def test_mismatched_decision_fails_closed(
    tmp_path,
    monkeypatch,
):
    proposals = write_json(
        tmp_path / "proposals.json",
        [proposal()],
    )

    monkeypatch.setattr(
        linkage,
        "search_experiment_records",
        lambda **kwargs: [
            experiment(decision="ACCEPTED")
        ],
    )

    with pytest.raises(linkage.ExperimentLifecycleLinkageError):
        linkage.get_proposal_experiment_lifecycle(
            "proposal_1",
            proposal_history_path=proposals,
            promotion_audit_path=tmp_path / "missing.json",
        )


def test_record_limit_full_page_fails_closed(
    tmp_path,
    monkeypatch,
):
    proposals = write_json(
        tmp_path / "proposals.json",
        [proposal()],
    )

    monkeypatch.setattr(
        linkage,
        "search_experiment_records",
        lambda **kwargs: [experiment()],
    )

    with pytest.raises(linkage.ExperimentLifecycleLinkageError):
        linkage.get_proposal_experiment_lifecycle(
            "proposal_1",
            proposal_history_path=proposals,
            promotion_audit_path=tmp_path / "missing.json",
            record_limit=1,
        )


def test_search_and_summary_preserve_all_proposals(
    tmp_path,
    monkeypatch,
):
    proposals = write_json(
        tmp_path / "proposals.json",
        [
            proposal(
                "proposal_1",
                status="REJECTED",
                decision="REJECTED",
                test_id="test_1",
            ),
            proposal(
                "proposal_2",
                status="PROPOSED",
                decision=None,
                test_id=None,
            ),
        ],
    )

    def fake_search(**kwargs):
        if kwargs.get("proposal_id") == "proposal_1":
            return [experiment()]
        return []

    monkeypatch.setattr(
        linkage,
        "search_experiment_records",
        fake_search,
    )

    records = linkage.search_proposal_experiment_lifecycles(
        proposal_history_path=proposals,
        promotion_audit_path=tmp_path / "missing.json",
    )

    assert [item["proposal_id"] for item in records] == [
        "proposal_1",
        "proposal_2",
    ]

    summary = linkage.summarize_proposal_experiment_lifecycles(
        proposal_history_path=proposals,
        promotion_audit_path=tmp_path / "missing.json",
    )

    assert summary["proposal_count"] == 2
    assert summary["proposals_with_experiment_evidence"] == 1
    assert summary["proposals_without_experiment_evidence"] == 1
    assert summary["proposals_with_promotion_evidence"] == 0
    assert summary["immutable_experiment_revision_count"] == 1
    assert summary["unique_test_ids"] == ["test_1"]


def test_search_filters_lifecycle_state(
    tmp_path,
    monkeypatch,
):
    proposals = write_json(
        tmp_path / "proposals.json",
        [
            proposal("proposal_1"),
            proposal(
                "proposal_2",
                status="PROPOSED",
                decision=None,
                test_id=None,
            ),
        ],
    )

    def fake_search(**kwargs):
        if kwargs.get("proposal_id") == "proposal_1":
            return [experiment()]
        return []

    monkeypatch.setattr(
        linkage,
        "search_experiment_records",
        fake_search,
    )

    rejected = linkage.search_proposal_experiment_lifecycles(
        proposal_history_path=proposals,
        promotion_audit_path=tmp_path / "missing.json",
        proposal_status="REJECTED",
        has_experiment_evidence=True,
        promotion_evidence_present=False,
    )

    assert [item["proposal_id"] for item in rejected] == [
        "proposal_1"
    ]


def test_promotion_without_proposal_provenance_fails_closed(
    tmp_path,
    monkeypatch,
):
    proposals = write_json(
        tmp_path / "proposals.json",
        [proposal()],
    )
    promotions = write_json(
        tmp_path / "promotions.json",
        [{"promotion_id": "promotion_orphan"}],
    )

    monkeypatch.setattr(
        linkage,
        "search_experiment_records",
        lambda **kwargs: [experiment()],
    )

    with pytest.raises(linkage.ExperimentLifecycleLinkageError):
        linkage.get_proposal_experiment_lifecycle(
            "proposal_1",
            proposal_history_path=proposals,
            promotion_audit_path=promotions,
        )


def test_safety_contract_is_explicit():
    assert linkage.DATABASE_CONTROL_AUTHORITY is False
    assert linkage.AUTOMATIC_CHAMPION_PROMOTION_ALLOWED is False
    assert linkage.UNATTENDED_PROMOTION_ALLOWED is False
    assert linkage.AUTOMATIC_ROLLBACK_ALLOWED is False
    assert linkage.REAL_MONEY_EXECUTION_ALLOWED is False


def test_production_module_contains_no_mutating_sql_or_file_writes():
    source = Path(linkage.__file__).read_text(
        encoding="utf-8",
    )

    forbidden = (
        "INSERT ",
        "UPDATE ",
        "DELETE ",
        "REPLACE ",
        "DROP TABLE",
        "ALTER TABLE",
        ".write_text(",
        ".write_bytes(",
        "os.replace",
        ".unlink(",
    )

    for token in forbidden:
        assert token not in source
