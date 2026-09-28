import json

import pytest

from python import learning_history
from python import strategy_proposals


def _parameters():
    return {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }


def _evidence():
    return {
        "version": "proposal_evidence_v1",
        "ready": True,
        "champion_version": "strategy_14",
        "development_rows": 65,
        "champion_rows": 65,
        "usable_outcome_rows": 65,
        "wins": 15,
        "losses": 50,
        "breakevens": 0,
        "invalid_outcome_rows": 0,
        "minimum_champion_development_rows": 25,
        "minimum_usable_outcome_rows": 25,
        "minimum_win_rows": 5,
        "minimum_loss_rows": 5,
        "selection_dataset_fingerprint": "a" * 64,
        "blocking_reasons": [],
    }


def _proposal():
    evidence = _evidence()

    return {
        "proposal_id": "proposal_recovery_001",
        "champion_version": "strategy_14",
        "status": "PROPOSED",
        "current_parameters": _parameters(),
        "proposed_parameters": {
            "score_threshold": 70,
        },
        "proposal_evidence": evidence,
    }


def _write_proposals(
    path,
    proposals,
):
    path.write_text(
        json.dumps(
            proposals,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def _recover(
    proposal_path,
    learning_path,
):
    return (
        learning_history
        .recover_learning_history_from_proposal_history(
            proposal_history_path=proposal_path,
            learning_history_path=learning_path,
        )
    )


def test_recovers_missing_learning_event_from_persisted_proposal(
    tmp_path,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    learning_path = (
        tmp_path
        / "learning_history.json"
    )

    _write_proposals(
        proposal_path,
        [_proposal()],
    )

    summary = _recover(
        proposal_path,
        learning_path,
    )

    assert summary == {
        "proposal_records": 1,
        "eligible_records": 1,
        "recovered": 1,
        "already_present": 0,
        "skipped_legacy": 0,
    }

    history = (
        learning_history
        .load_learning_history(
            learning_path
        )
    )

    assert len(history) == 1

    assert (
        history[0]["result"]
        == "PROPOSAL_CREATED"
    )

    assert (
        history[0]["proposal_id"]
        == "proposal_recovery_001"
    )


def test_recovery_is_idempotent_after_restart(
    tmp_path,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    learning_path = (
        tmp_path
        / "learning_history.json"
    )

    _write_proposals(
        proposal_path,
        [_proposal()],
    )

    first = _recover(
        proposal_path,
        learning_path,
    )

    second = _recover(
        proposal_path,
        learning_path,
    )

    assert first["recovered"] == 1

    assert second == {
        "proposal_records": 1,
        "eligible_records": 1,
        "recovered": 0,
        "already_present": 1,
        "skipped_legacy": 0,
    }

    assert len(
        learning_history.load_learning_history(
            learning_path
        )
    ) == 1


def test_recovery_skips_legacy_proposal_without_step13_evidence(
    tmp_path,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    learning_path = (
        tmp_path
        / "learning_history.json"
    )

    legacy = {
        "proposal_id": "legacy_001",
        "champion_version": "strategy_14",
        "status": "TESTING",
    }

    _write_proposals(
        proposal_path,
        [legacy],
    )

    summary = _recover(
        proposal_path,
        learning_path,
    )

    assert summary == {
        "proposal_records": 1,
        "eligible_records": 0,
        "recovered": 0,
        "already_present": 0,
        "skipped_legacy": 1,
    }

    assert not learning_path.exists()


def test_recovery_handles_mixed_legacy_and_modern_history(
    tmp_path,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    learning_path = (
        tmp_path
        / "learning_history.json"
    )

    legacy = {
        "proposal_id": "legacy_001",
        "champion_version": "strategy_14",
        "status": "ARCHIVED_TEST",
    }

    _write_proposals(
        proposal_path,
        [
            legacy,
            _proposal(),
        ],
    )

    summary = _recover(
        proposal_path,
        learning_path,
    )

    assert summary == {
        "proposal_records": 2,
        "eligible_records": 1,
        "recovered": 1,
        "already_present": 0,
        "skipped_legacy": 1,
    }


def test_matching_existing_learning_event_is_not_duplicated(
    tmp_path,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    learning_path = (
        tmp_path
        / "learning_history.json"
    )

    proposal = _proposal()

    _write_proposals(
        proposal_path,
        [proposal],
    )

    existing = (
        learning_history
        .build_learning_history_record(
            champion_version=proposal[
                "champion_version"
            ],
            current_parameters=proposal[
                "current_parameters"
            ],
            proposal_evidence=proposal[
                "proposal_evidence"
            ],
            proposal=proposal,
        )
    )

    assert (
        learning_history
        .record_learning_history(
            existing,
            learning_path,
        )
    )

    summary = _recover(
        proposal_path,
        learning_path,
    )

    assert summary["recovered"] == 0
    assert summary["already_present"] == 1

    assert len(
        learning_history.load_learning_history(
            learning_path
        )
    ) == 1


def test_conflicting_existing_learning_event_fails_closed(
    tmp_path,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    learning_path = (
        tmp_path
        / "learning_history.json"
    )

    proposal = _proposal()

    _write_proposals(
        proposal_path,
        [proposal],
    )

    conflicting = (
        learning_history
        .build_learning_history_record(
            champion_version=proposal[
                "champion_version"
            ],
            current_parameters=proposal[
                "current_parameters"
            ],
            proposal_evidence=proposal[
                "proposal_evidence"
            ],
            proposal=None,
        )
    )

    assert (
        learning_history
        .record_learning_history(
            conflicting,
            learning_path,
        )
    )

    before = learning_path.read_bytes()

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        _recover(
            proposal_path,
            learning_path,
        )

    assert (
        learning_path.read_bytes()
        == before
    )


def test_corrupt_proposal_history_fails_closed(
    tmp_path,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    learning_path = (
        tmp_path
        / "learning_history.json"
    )

    proposal_path.write_text(
        '{"broken": ',
        encoding="utf-8",
    )

    before = proposal_path.read_bytes()

    with pytest.raises(
        strategy_proposals
        .StrategyProposalPersistenceError
    ):
        _recover(
            proposal_path,
            learning_path,
        )

    assert (
        proposal_path.read_bytes()
        == before
    )

    assert not learning_path.exists()


def test_non_list_proposal_history_fails_closed(
    tmp_path,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    learning_path = (
        tmp_path
        / "learning_history.json"
    )

    _write_proposals(
        proposal_path,
        {
            "unexpected": "shape",
        },
    )

    before = proposal_path.read_bytes()

    with pytest.raises(
        strategy_proposals
        .StrategyProposalPersistenceError
    ):
        _recover(
            proposal_path,
            learning_path,
        )

    assert (
        proposal_path.read_bytes()
        == before
    )

    assert not learning_path.exists()


def test_corrupt_learning_history_fails_closed(
    tmp_path,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    learning_path = (
        tmp_path
        / "learning_history.json"
    )

    _write_proposals(
        proposal_path,
        [_proposal()],
    )

    learning_path.write_text(
        '{"broken": ',
        encoding="utf-8",
    )

    proposal_before = (
        proposal_path.read_bytes()
    )

    learning_before = (
        learning_path.read_bytes()
    )

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        _recover(
            proposal_path,
            learning_path,
        )

    assert (
        proposal_path.read_bytes()
        == proposal_before
    )

    assert (
        learning_path.read_bytes()
        == learning_before
    )


def test_recovery_never_rewrites_proposal_history(
    tmp_path,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    learning_path = (
        tmp_path
        / "learning_history.json"
    )

    proposals = [
        {
            "proposal_id": "legacy_001",
            "champion_version": "strategy_14",
            "status": "ARCHIVED_TEST",
        },
        _proposal(),
    ]

    _write_proposals(
        proposal_path,
        proposals,
    )

    before = proposal_path.read_bytes()

    _recover(
        proposal_path,
        learning_path,
    )

    assert (
        proposal_path.read_bytes()
        == before
    )
