from copy import deepcopy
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


def _evidence(
    ready=True,
):
    return {
        "version": "proposal_evidence_v1",
        "ready": ready,
        "champion_version": "strategy_14",
        "development_rows": 65 if ready else 10,
        "champion_rows": 65 if ready else 10,
        "usable_outcome_rows": 65 if ready else 10,
        "wins": 15 if ready else 2,
        "losses": 50 if ready else 8,
        "breakevens": 0,
        "invalid_outcome_rows": 0,
        "minimum_champion_development_rows": 25,
        "minimum_usable_outcome_rows": 25,
        "minimum_win_rows": 5,
        "minimum_loss_rows": 5,
        "selection_dataset_fingerprint": "a" * 64,
        "blocking_reasons": (
            []
            if ready
            else [
                "minimum_champion_development_rows",
                "minimum_usable_outcome_rows",
                "minimum_win_rows",
            ]
        ),
    }


def _proposal(
    evidence=None,
):
    if evidence is None:
        evidence = _evidence()

    return {
        "proposal_id": "proposal_evaluation_001",
        "champion_version": "strategy_14",
        "status": "PROPOSED",
        "current_parameters": _parameters(),
        "proposed_parameters": {
            "score_threshold": 70,
        },
        "proposal_evidence": deepcopy(
            evidence
        ),
    }


def _paths(
    tmp_path,
    monkeypatch,
):
    proposal_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    learning_path = (
        tmp_path
        / "learning_history.json"
    )

    monkeypatch.setattr(
        strategy_proposals,
        "PROPOSAL_HISTORY_PATH",
        proposal_path,
    )

    return (
        proposal_path,
        learning_path,
    )


def _patch_evidence(
    monkeypatch,
    evidence,
):
    monkeypatch.setattr(
        learning_history,
        "proposal_selection_provenance_is_valid",
        lambda dataset: True,
        raising=False,
    )

    monkeypatch.setattr(
        learning_history,
        "assess_proposal_evidence",
        lambda dataset, champion_version: deepcopy(
            evidence
        ),
        raising=False,
    )


def _evaluate(
    learning_path,
):
    return (
        learning_history
        .evaluate_and_record_learning(
            champion_version="strategy_14",
            current_parameters=_parameters(),
            paper_summary={
                "closed_trades": [],
            },
            selection_dataset={
                "protected": "selection",
            },
            learning_history_path=learning_path,
        )
    )


def test_active_proposal_skips_new_evaluation(
    tmp_path,
    monkeypatch,
):
    _, learning_path = _paths(
        tmp_path,
        monkeypatch,
    )

    monkeypatch.setattr(
        strategy_proposals,
        "active_proposal_exists",
        lambda champion_version: True,
    )

    def must_not_assess(
        *args,
        **kwargs,
    ):
        raise AssertionError(
            "Evidence must not be assessed while "
            "an active proposal blocks evaluation."
        )

    monkeypatch.setattr(
        learning_history,
        "proposal_selection_provenance_is_valid",
        must_not_assess,
        raising=False,
    )

    result = _evaluate(
        learning_path
    )

    assert (
        result["status"]
        == "SKIPPED_ACTIVE_PROPOSAL"
    )

    assert result["history_recorded"] is False
    assert result["history_id"] is None
    assert result["proposal"] is None
    assert result["proposal_evidence"] is None
    assert not learning_path.exists()


def test_invalid_selection_provenance_is_not_recorded(
    tmp_path,
    monkeypatch,
):
    _, learning_path = _paths(
        tmp_path,
        monkeypatch,
    )

    monkeypatch.setattr(
        strategy_proposals,
        "active_proposal_exists",
        lambda champion_version: False,
    )

    monkeypatch.setattr(
        learning_history,
        "proposal_selection_provenance_is_valid",
        lambda dataset: False,
        raising=False,
    )

    def must_not_assess(
        *args,
        **kwargs,
    ):
        raise AssertionError(
            "Invalid provenance must not reach evidence assessment."
        )

    monkeypatch.setattr(
        learning_history,
        "assess_proposal_evidence",
        must_not_assess,
        raising=False,
    )

    result = _evaluate(
        learning_path
    )

    assert (
        result["status"]
        == "SKIPPED_INVALID_SELECTION"
    )

    assert result["history_recorded"] is False
    assert result["history_id"] is None
    assert not learning_path.exists()


def test_insufficient_evidence_records_no_proposal(
    tmp_path,
    monkeypatch,
):
    _, learning_path = _paths(
        tmp_path,
        monkeypatch,
    )

    evidence = _evidence(
        ready=False
    )

    monkeypatch.setattr(
        strategy_proposals,
        "active_proposal_exists",
        lambda champion_version: False,
    )

    _patch_evidence(
        monkeypatch,
        evidence,
    )

    def must_not_propose(
        *args,
        **kwargs,
    ):
        raise AssertionError(
            "Insufficient evidence must not generate a proposal."
        )

    monkeypatch.setattr(
        strategy_proposals,
        "propose_strategy",
        must_not_propose,
    )

    result = _evaluate(
        learning_path
    )

    assert result["status"] == "NO_PROPOSAL"
    assert result["history_recorded"] is True
    assert result["proposal"] is None

    history = (
        learning_history
        .load_learning_history(
            learning_path
        )
    )

    assert len(history) == 1
    assert history[0]["result"] == "NO_PROPOSAL"
    assert history[0]["proposal_id"] is None
    assert history[0]["proposal_evidence"] == evidence


def test_ready_evaluation_without_candidate_records_no_proposal(
    tmp_path,
    monkeypatch,
):
    _, learning_path = _paths(
        tmp_path,
        monkeypatch,
    )

    evidence = _evidence()

    monkeypatch.setattr(
        strategy_proposals,
        "active_proposal_exists",
        lambda champion_version: False,
    )

    _patch_evidence(
        monkeypatch,
        evidence,
    )

    monkeypatch.setattr(
        strategy_proposals,
        "propose_strategy",
        lambda **kwargs: None,
    )

    result = _evaluate(
        learning_path
    )

    assert result["status"] == "NO_PROPOSAL"
    assert result["history_recorded"] is True
    assert result["proposal"] is None

    history = (
        learning_history
        .load_learning_history(
            learning_path
        )
    )

    assert len(history) == 1
    assert history[0]["result"] == "NO_PROPOSAL"


def test_created_proposal_records_matching_learning_event(
    tmp_path,
    monkeypatch,
):
    _, learning_path = _paths(
        tmp_path,
        monkeypatch,
    )

    evidence = _evidence()
    proposal = _proposal(
        evidence
    )

    monkeypatch.setattr(
        strategy_proposals,
        "active_proposal_exists",
        lambda champion_version: False,
    )

    _patch_evidence(
        monkeypatch,
        evidence,
    )

    monkeypatch.setattr(
        strategy_proposals,
        "propose_strategy",
        lambda **kwargs: deepcopy(
            proposal
        ),
    )

    result = _evaluate(
        learning_path
    )

    assert (
        result["status"]
        == "PROPOSAL_CREATED"
    )

    assert result["history_recorded"] is True

    assert (
        result["proposal"]["proposal_id"]
        == proposal["proposal_id"]
    )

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
        == proposal["proposal_id"]
    )


def test_same_evaluation_is_not_proposed_again_after_restart(
    tmp_path,
    monkeypatch,
):
    _, learning_path = _paths(
        tmp_path,
        monkeypatch,
    )

    evidence = _evidence()

    existing = (
        learning_history
        .build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=_parameters(),
            proposal_evidence=evidence,
            proposal=None,
        )
    )

    assert (
        learning_history
        .record_learning_history(
            existing,
            learning_path,
        )
    )

    monkeypatch.setattr(
        strategy_proposals,
        "active_proposal_exists",
        lambda champion_version: False,
    )

    _patch_evidence(
        monkeypatch,
        evidence,
    )

    def must_not_propose(
        *args,
        **kwargs,
    ):
        raise AssertionError(
            "Already-recorded evaluation must not "
            "run proposal generation again."
        )

    monkeypatch.setattr(
        strategy_proposals,
        "propose_strategy",
        must_not_propose,
    )

    result = _evaluate(
        learning_path
    )

    assert (
        result["status"]
        == "ALREADY_RECORDED"
    )

    assert result["history_recorded"] is False

    assert (
        result["history_id"]
        == existing["history_id"]
    )

    assert len(
        learning_history.load_learning_history(
            learning_path
        )
    ) == 1


def test_prior_crash_is_recovered_before_active_proposal_skip(
    tmp_path,
    monkeypatch,
):
    proposal_path, learning_path = _paths(
        tmp_path,
        monkeypatch,
    )

    proposal = _proposal()

    assert (
        strategy_proposals.save_proposal(
            deepcopy(
                proposal
            )
        )
    )

    assert proposal_path.exists()
    assert not learning_path.exists()

    def must_not_assess(
        *args,
        **kwargs,
    ):
        raise AssertionError(
            "Recovered active proposal must skip "
            "a fresh learning evaluation."
        )

    monkeypatch.setattr(
        learning_history,
        "proposal_selection_provenance_is_valid",
        must_not_assess,
        raising=False,
    )

    result = _evaluate(
        learning_path
    )

    assert (
        result["recovery"]["recovered"]
        == 1
    )

    assert (
        result["status"]
        == "SKIPPED_ACTIVE_PROPOSAL"
    )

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
        == proposal["proposal_id"]
    )


def test_learning_write_failure_after_proposal_save_is_recoverable(
    tmp_path,
    monkeypatch,
):
    proposal_path, learning_path = _paths(
        tmp_path,
        monkeypatch,
    )

    evidence = _evidence()
    proposal = _proposal(
        evidence
    )

    monkeypatch.setattr(
        strategy_proposals,
        "active_proposal_exists",
        lambda champion_version: False,
    )

    _patch_evidence(
        monkeypatch,
        evidence,
    )

    def save_then_return(
        **kwargs,
    ):
        assert (
            strategy_proposals.save_proposal(
                deepcopy(
                    proposal
                )
            )
        )

        return deepcopy(
            proposal
        )

    monkeypatch.setattr(
        strategy_proposals,
        "propose_strategy",
        save_then_return,
    )

    real_record = (
        learning_history
        .record_learning_history
    )

    def fail_learning_write(
        *args,
        **kwargs,
    ):
        raise (
            learning_history
            .LearningHistoryPersistenceError(
                "simulated learning-history write failure"
            )
        )

    monkeypatch.setattr(
        learning_history,
        "record_learning_history",
        fail_learning_write,
    )

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        _evaluate(
            learning_path
        )

    assert proposal_path.exists()
    assert not learning_path.exists()

    persisted_proposals = json.loads(
        proposal_path.read_text(
            encoding="utf-8"
        )
    )

    assert len(
        persisted_proposals
    ) == 1

    assert (
        persisted_proposals[0]["proposal_id"]
        == proposal["proposal_id"]
    )

    monkeypatch.setattr(
        learning_history,
        "record_learning_history",
        real_record,
    )

    recovery = (
        learning_history
        .recover_learning_history_from_proposal_history(
            proposal_history_path=proposal_path,
            learning_history_path=learning_path,
        )
    )

    assert recovery["recovered"] == 1

    history = (
        learning_history
        .load_learning_history(
            learning_path
        )
    )

    assert len(history) == 1

    assert (
        history[0]["proposal_id"]
        == proposal["proposal_id"]
    )


def test_no_proposal_learning_write_failure_creates_no_proposal(
    tmp_path,
    monkeypatch,
):
    proposal_path, learning_path = _paths(
        tmp_path,
        monkeypatch,
    )

    evidence = _evidence()

    monkeypatch.setattr(
        strategy_proposals,
        "active_proposal_exists",
        lambda champion_version: False,
    )

    _patch_evidence(
        monkeypatch,
        evidence,
    )

    monkeypatch.setattr(
        strategy_proposals,
        "propose_strategy",
        lambda **kwargs: None,
    )

    def fail_learning_write(
        *args,
        **kwargs,
    ):
        raise (
            learning_history
            .LearningHistoryPersistenceError(
                "simulated learning-history write failure"
            )
        )

    monkeypatch.setattr(
        learning_history,
        "record_learning_history",
        fail_learning_write,
    )

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        _evaluate(
            learning_path
        )

    assert not proposal_path.exists()
    assert not learning_path.exists()
