from copy import deepcopy
from datetime import datetime

import pytest

from python import learning_history


def _fingerprint(
    character="a",
):
    return character * 64


def _parameters():
    return {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }


def _evidence(
    *,
    champion_version="strategy_14",
    fingerprint=None,
    ready=True,
):
    if fingerprint is None:
        fingerprint = _fingerprint()

    return {
        "version": "proposal_evidence_v1",
        "ready": ready,
        "champion_version": champion_version,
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
        "selection_dataset_fingerprint": (
            fingerprint
        ),
        "blocking_reasons": (
            []
            if ready
            else [
                "minimum_usable_outcome_rows"
            ]
        ),
    }


def _proposal(
    evidence,
):
    return {
        "proposal_id": (
            "proposal_20260928_120000"
        ),
        "champion_version": "strategy_14",
        "current_parameters": (
            _parameters()
        ),
        "proposed_parameters": {
            "score_threshold": 70,
        },
        "proposal_evidence": deepcopy(
            evidence
        ),
    }


def test_build_no_proposal_learning_record():
    parameters = _parameters()
    evidence = _evidence()

    record = (
        learning_history
        .build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=parameters,
            proposal_evidence=evidence,
            proposal=None,
        )
    )

    expected_history_id = (
        learning_history
        .build_learning_history_id(
            champion_version="strategy_14",
            selection_dataset_fingerprint=(
                _fingerprint()
            ),
            current_parameters=parameters,
        )
    )

    assert record[
        "version"
    ] == "learning_history_v1"

    assert record[
        "history_id"
    ] == expected_history_id

    assert record[
        "champion_version"
    ] == "strategy_14"

    assert record[
        "current_parameters"
    ] == parameters

    assert record[
        "selection_dataset_fingerprint"
    ] == _fingerprint()

    assert record[
        "proposal_evidence"
    ] == evidence

    assert record[
        "result"
    ] == "NO_PROPOSAL"

    assert record[
        "proposal_id"
    ] is None

    recorded_at = datetime.fromisoformat(
        record["recorded_at"]
    )

    assert (
        recorded_at.tzinfo
        is not None
    )


def test_build_proposal_created_learning_record():
    evidence = _evidence()

    proposal = _proposal(
        evidence
    )

    record = (
        learning_history
        .build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=(
                _parameters()
            ),
            proposal_evidence=evidence,
            proposal=proposal,
        )
    )

    assert record[
        "result"
    ] == "PROPOSAL_CREATED"

    assert record[
        "proposal_id"
    ] == (
        "proposal_20260928_120000"
    )


def test_learning_record_builder_does_not_mutate_inputs():
    parameters = _parameters()
    evidence = _evidence()

    proposal = _proposal(
        evidence
    )

    parameters_before = deepcopy(
        parameters
    )

    evidence_before = deepcopy(
        evidence
    )

    proposal_before = deepcopy(
        proposal
    )

    learning_history.build_learning_history_record(
        champion_version="strategy_14",
        current_parameters=parameters,
        proposal_evidence=evidence,
        proposal=proposal,
    )

    assert parameters == parameters_before
    assert evidence == evidence_before
    assert proposal == proposal_before


def test_learning_record_rejects_evidence_champion_mismatch():
    evidence = _evidence(
        champion_version="strategy_13"
    )

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        learning_history.build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=(
                _parameters()
            ),
            proposal_evidence=evidence,
            proposal=None,
        )


def test_learning_record_rejects_evidence_fingerprint_mismatch():
    evidence = _evidence(
        fingerprint=_fingerprint(
            "b"
        )
    )

    evidence[
        "selection_dataset_fingerprint"
    ] = _fingerprint(
        "a"
    )

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        learning_history.build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=(
                _parameters()
            ),
            proposal_evidence=evidence,
            proposal=None,
            selection_dataset_fingerprint=(
                _fingerprint("b")
            ),
        )


def test_learning_record_rejects_raw_rows_in_evidence():
    evidence = _evidence()

    evidence["rows"] = [
        {
            "trade_id": "secret-row",
        }
    ]

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        learning_history.build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=(
                _parameters()
            ),
            proposal_evidence=evidence,
            proposal=None,
        )


def test_learning_record_rejects_raw_features_in_evidence():
    evidence = _evidence()

    evidence["features"] = {
        "liquidity_usd": 12345.0,
    }

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        learning_history.build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=(
                _parameters()
            ),
            proposal_evidence=evidence,
            proposal=None,
        )


def test_created_proposal_requires_ready_evidence():
    evidence = _evidence(
        ready=False
    )

    proposal = _proposal(
        evidence
    )

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        learning_history.build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=(
                _parameters()
            ),
            proposal_evidence=evidence,
            proposal=proposal,
        )


def test_created_proposal_requires_proposal_id():
    evidence = _evidence()

    proposal = _proposal(
        evidence
    )

    proposal[
        "proposal_id"
    ] = ""

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        learning_history.build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=(
                _parameters()
            ),
            proposal_evidence=evidence,
            proposal=proposal,
        )


def test_created_proposal_requires_matching_champion():
    evidence = _evidence()

    proposal = _proposal(
        evidence
    )

    proposal[
        "champion_version"
    ] = "strategy_13"

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        learning_history.build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=(
                _parameters()
            ),
            proposal_evidence=evidence,
            proposal=proposal,
        )


def test_created_proposal_requires_matching_evidence():
    evidence = _evidence()

    proposal = _proposal(
        evidence
    )

    proposal[
        "proposal_evidence"
    ][
        "wins"
    ] = 999

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        learning_history.build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=(
                _parameters()
            ),
            proposal_evidence=evidence,
            proposal=proposal,
        )


def test_learning_record_round_trip_survives_restart(
    tmp_path,
):
    path = (
        tmp_path
        / "learning_history.json"
    )

    evidence = _evidence()

    record = (
        learning_history
        .build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=(
                _parameters()
            ),
            proposal_evidence=evidence,
            proposal=None,
        )
    )

    assert (
        learning_history
        .record_learning_history(
            record,
            path,
        )
        is True
    )

    reloaded = (
        learning_history
        .load_learning_history(
            path
        )
    )

    assert reloaded == [
        record
    ]

    assert (
        learning_history
        .learning_history_contains(
            record["history_id"],
            path,
        )
        is True
    )


def test_same_evaluation_is_not_recorded_twice_after_reload(
    tmp_path,
):
    path = (
        tmp_path
        / "learning_history.json"
    )

    evidence = _evidence()

    first = (
        learning_history
        .build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=(
                _parameters()
            ),
            proposal_evidence=evidence,
            proposal=None,
        )
    )

    assert (
        learning_history
        .record_learning_history(
            first,
            path,
        )
        is True
    )

    second = (
        learning_history
        .build_learning_history_record(
            champion_version="strategy_14",
            current_parameters=(
                _parameters()
            ),
            proposal_evidence=deepcopy(
                evidence
            ),
            proposal=None,
        )
    )

    assert (
        second["history_id"]
        == first["history_id"]
    )

    assert (
        learning_history
        .record_learning_history(
            second,
            path,
        )
        is False
    )

    assert len(
        learning_history
        .load_learning_history(
            path
        )
    ) == 1
