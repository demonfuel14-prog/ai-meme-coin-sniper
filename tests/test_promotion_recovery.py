from copy import deepcopy

import pytest

import python.champion_promotion_transaction as transaction_module
from python.champion_config_store import (
    build_champion_config,
    build_parameter_fingerprint,
    initialize_champion_config,
    load_champion_config,
)
from python.champion_promotion_contract import (
    PROMOTION_TX_COMPLETED,
    PROMOTION_TX_PREPARED,
    PROMOTION_TX_RECOVERY_REQUIRED,
)
from python.champion_promotion_transaction import (
    PromotionTransactionError,
    execute_atomic_champion_promotion,
)
from python.experiment_contract import (
    DECISION_ACCEPTED,
    PROMOTION_STATUS_PENDING_MANUAL,
    PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION,
    TEST_STATUS_DECIDED,
)
from python.manual_promotion import (
    MANUAL_PROMOTION_GATE_VERSION,
)
from python.promotion_audit import (
    PromotionAuditError,
    append_promotion_audit_record,
    load_promotion_audit_history,
)
from python.promotion_recovery import (
    PROMOTION_RECOVERY_VERSION,
    PromotionRecoveryError,
    load_promotion_recovery_state,
    mark_promotion_recovery_committing,
    prepare_promotion_recovery_intent,
    recover_interrupted_promotion,
)
from python.promotion_request import (
    PROMOTION_REQUEST_STATUS_AUTHORIZED,
    PROMOTION_REQUEST_VERSION,
)


CHAMPION_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}

CANDIDATE_PARAMETERS = {
    "score_threshold": 70,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def _champion():
    return build_champion_config(
        "strategy_14",
        CHAMPION_PARAMETERS,
    )


def _candidate():
    return build_champion_config(
        "strategy_14_candidate",
        CANDIDATE_PARAMETERS,
    )


def _experiment():
    return {
        "test_id": "test_001",
        "proposal_id": "proposal_001",
        "status": TEST_STATUS_DECIDED,
        "decision": DECISION_ACCEPTED,
        "promotion_status": (
            PROMOTION_STATUS_PENDING_MANUAL
        ),
        "champion_version": "strategy_14",
        "challenger_version": (
            "strategy_14_candidate"
        ),
        "champion_parameters": dict(
            CHAMPION_PARAMETERS
        ),
        "challenger_parameters": dict(
            CANDIDATE_PARAMETERS
        ),
        "automatic_promotion_allowed": False,
        "experiment_can_mutate_champion": False,
        "real_money_execution_allowed": False,
    }


def _proposal():
    return {
        "proposal_id": "proposal_001",
        "test_id": "test_001",
        "status": (
            PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION
        ),
        "champion_version": "strategy_14",
        "proposed_challenger_version": (
            "strategy_14_candidate"
        ),
        "current_parameters": dict(
            CHAMPION_PARAMETERS
        ),
        "proposed_parameters": {
            "score_threshold": 70,
        },
        "automatic_promotion_allowed": False,
    }


def _request():
    champion = _champion()

    return {
        "request_id": "promotion_request_test_001",
        "request_version": PROMOTION_REQUEST_VERSION,
        "status": PROMOTION_REQUEST_STATUS_AUTHORIZED,
        "test_id": "test_001",
        "proposal_id": "proposal_001",
        "from_champion_version": "strategy_14",
        "candidate_version": "strategy_14_candidate",
        "from_parameters": dict(
            CHAMPION_PARAMETERS
        ),
        "candidate_parameters": dict(
            CANDIDATE_PARAMETERS
        ),
        "from_parameters_fingerprint": (
            champion["parameters_fingerprint"]
        ),
        "candidate_parameters_fingerprint": (
            build_parameter_fingerprint(
                CANDIDATE_PARAMETERS
            )
        ),
        "manual_gate_version": (
            MANUAL_PROMOTION_GATE_VERSION
        ),
        "manual_approval_received": True,
        "requires_manual_execution": True,
        "automatic_execution": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "automatic_rollback_allowed": False,
        "champion_mutation_performed": False,
        "transaction_executed": False,
        "rollback_executed": False,
    }


def _paths(tmp_path):
    return (
        tmp_path / "champion_config.json",
        tmp_path / "promotion_audit_history.json",
        tmp_path / "promotion_recovery_state.json",
    )


def test_recovery_version_is_frozen():
    assert (
        PROMOTION_RECOVERY_VERSION
        == "promotion_recovery_v1"
    )


def test_prepare_persists_prepared_intent(
    tmp_path,
):
    _, _, recovery_path = _paths(
        tmp_path
    )

    state = prepare_promotion_recovery_intent(
        previous_champion=_champion(),
        new_champion=_candidate(),
        promotion_request=_request(),
        path=recovery_path,
    )

    assert (
        state["status"]
        == PROMOTION_TX_PREPARED
    )

    assert recovery_path.exists()

    persisted = load_promotion_recovery_state(
        recovery_path
    )

    assert persisted == state


def test_prepare_does_not_mutate_inputs(
    tmp_path,
):
    _, _, recovery_path = _paths(
        tmp_path
    )

    source = _champion()
    target = _candidate()
    request = _request()

    source_before = deepcopy(source)
    target_before = deepcopy(target)
    request_before = deepcopy(request)

    prepare_promotion_recovery_intent(
        previous_champion=source,
        new_champion=target,
        promotion_request=request,
        path=recovery_path,
    )

    assert source == source_before
    assert target == target_before
    assert request == request_before


def test_corrupt_recovery_hash_fails_closed(
    tmp_path,
):
    import json

    _, _, recovery_path = _paths(
        tmp_path
    )

    prepare_promotion_recovery_intent(
        previous_champion=_champion(),
        new_champion=_candidate(),
        promotion_request=_request(),
        path=recovery_path,
    )

    raw = json.loads(
        recovery_path.read_text(
            encoding="utf-8-sig"
        )
    )

    raw["target_champion"][
        "champion_version"
    ] = "tampered"

    recovery_path.write_text(
        json.dumps(raw),
        encoding="utf-8",
    )

    with pytest.raises(
        PromotionRecoveryError
    ):
        load_promotion_recovery_state(
            recovery_path
        )


def test_source_champion_restart_is_safe_retry(
    tmp_path,
):
    _, audit_path, recovery_path = _paths(
        tmp_path
    )

    prepare_promotion_recovery_intent(
        previous_champion=_champion(),
        new_champion=_candidate(),
        promotion_request=_request(),
        path=recovery_path,
    )

    result = recover_interrupted_promotion(
        current_champion=_champion(),
        promotion_request=_request(),
        audit_path=audit_path,
        recovery_path=recovery_path,
    )

    assert result["recovery_detected"] is True
    assert result["recovery_performed"] is False
    assert result["restart_retry_safe"] is True

    assert (
        result["champion_mutation_performed"]
        is False
    )

    assert (
        result["audit_record_appended"]
        is False
    )


def test_conflicting_champion_fails_closed(
    tmp_path,
):
    _, audit_path, recovery_path = _paths(
        tmp_path
    )

    prepare_promotion_recovery_intent(
        previous_champion=_champion(),
        new_champion=_candidate(),
        promotion_request=_request(),
        path=recovery_path,
    )

    other = build_champion_config(
        "strategy_other",
        CHAMPION_PARAMETERS,
    )

    with pytest.raises(
        PromotionRecoveryError
    ):
        recover_interrupted_promotion(
            current_champion=other,
            promotion_request=_request(),
            audit_path=audit_path,
            recovery_path=recovery_path,
        )


def test_normal_transaction_finishes_recovery_state(
    tmp_path,
):
    champion_path, audit_path, recovery_path = (
        _paths(
            tmp_path
        )
    )

    initialize_champion_config(
        "strategy_14",
        CHAMPION_PARAMETERS,
        path=champion_path,
    )

    result = execute_atomic_champion_promotion(
        experiment_result=_experiment(),
        proposal=_proposal(),
        promotion_request=_request(),
        champion_path=champion_path,
        audit_path=audit_path,
        recovery_path=recovery_path,
    )

    assert (
        result["status"]
        == PROMOTION_TX_COMPLETED
    )

    state = load_promotion_recovery_state(
        recovery_path
    )

    assert (
        state["status"]
        == PROMOTION_TX_COMPLETED
    )

    assert (
        state["target_champion"][
            "champion_version"
        ]
        == "strategy_14_candidate"
    )

    history = load_promotion_audit_history(
        audit_path
    )

    assert len(history) == 1


def test_post_commit_audit_failure_recovers_on_retry(
    tmp_path,
    monkeypatch,
):
    champion_path, audit_path, recovery_path = (
        _paths(
            tmp_path
        )
    )

    initialize_champion_config(
        "strategy_14",
        CHAMPION_PARAMETERS,
        path=champion_path,
    )

    def fail_audit(**kwargs):
        raise PromotionAuditError(
            "simulated crash window"
        )

    monkeypatch.setattr(
        transaction_module,
        "append_promotion_audit_record",
        fail_audit,
    )

    with pytest.raises(
        PromotionTransactionError
    ) as error:
        execute_atomic_champion_promotion(
            experiment_result=_experiment(),
            proposal=_proposal(),
            promotion_request=_request(),
            champion_path=champion_path,
            audit_path=audit_path,
            recovery_path=recovery_path,
        )

    assert (
        error.value.status
        == PROMOTION_TX_RECOVERY_REQUIRED
    )

    champion = load_champion_config(
        champion_path
    )

    assert (
        champion["champion_version"]
        == "strategy_14_candidate"
    )

    assert (
        load_promotion_audit_history(
            audit_path
        )
        == []
    )

    # Retry simulates process restart. Recovery owns
    # its audit writer separately and may repair the
    # missing audit without rewriting Champion.
    result = execute_atomic_champion_promotion(
        experiment_result=_experiment(),
        proposal=_proposal(),
        promotion_request=_request(),
        champion_path=champion_path,
        audit_path=audit_path,
        recovery_path=recovery_path,
    )

    assert (
        result["status"]
        == PROMOTION_TX_COMPLETED
    )

    assert result["idempotent_replay"] is True

    assert (
        result["champion_mutation_performed"]
        is False
    )

    assert (
        result["transaction_executed"]
        is False
    )

    champion_after = load_champion_config(
        champion_path
    )

    assert champion_after == champion

    history = load_promotion_audit_history(
        audit_path
    )

    assert len(history) == 1

    state = load_promotion_recovery_state(
        recovery_path
    )

    assert (
        state["status"]
        == PROMOTION_TX_COMPLETED
    )


def test_post_audit_restart_marks_completed(
    tmp_path,
):
    _, audit_path, recovery_path = _paths(
        tmp_path
    )

    source = _champion()
    target = _candidate()
    request = _request()

    prepare_promotion_recovery_intent(
        previous_champion=source,
        new_champion=target,
        promotion_request=request,
        path=recovery_path,
    )

    mark_promotion_recovery_committing(
        request_id=request["request_id"],
        path=recovery_path,
    )

    append_promotion_audit_record(
        previous_champion=source,
        new_champion=target,
        promotion_request=request,
        path=audit_path,
    )

    result = recover_interrupted_promotion(
        current_champion=target,
        promotion_request=request,
        audit_path=audit_path,
        recovery_path=recovery_path,
    )

    assert result["recovery_detected"] is True
    assert result["recovery_performed"] is True

    assert (
        result["audit_record_appended"]
        is False
    )

    assert (
        result["champion_mutation_performed"]
        is False
    )

    state = load_promotion_recovery_state(
        recovery_path
    )

    assert (
        state["status"]
        == PROMOTION_TX_COMPLETED
    )

    assert len(
        load_promotion_audit_history(
            audit_path
        )
    ) == 1


def test_completed_transaction_replay_stays_idempotent(
    tmp_path,
):
    champion_path, audit_path, recovery_path = (
        _paths(
            tmp_path
        )
    )

    initialize_champion_config(
        "strategy_14",
        CHAMPION_PARAMETERS,
        path=champion_path,
    )

    execute_atomic_champion_promotion(
        experiment_result=_experiment(),
        proposal=_proposal(),
        promotion_request=_request(),
        champion_path=champion_path,
        audit_path=audit_path,
        recovery_path=recovery_path,
    )

    before = load_champion_config(
        champion_path
    )

    replay = execute_atomic_champion_promotion(
        experiment_result=_experiment(),
        proposal=_proposal(),
        promotion_request=_request(),
        champion_path=champion_path,
        audit_path=audit_path,
        recovery_path=recovery_path,
    )

    after = load_champion_config(
        champion_path
    )

    assert replay["idempotent_replay"] is True

    assert (
        replay["transaction_executed"]
        is False
    )

    assert before == after

    assert len(
        load_promotion_audit_history(
            audit_path
        )
    ) == 1


@pytest.mark.parametrize(
    "field",
    [
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
    ],
)
def test_recovery_keeps_safety_boundaries_locked(
    tmp_path,
    field,
):
    _, audit_path, recovery_path = _paths(
        tmp_path
    )

    prepare_promotion_recovery_intent(
        previous_champion=_champion(),
        new_champion=_candidate(),
        promotion_request=_request(),
        path=recovery_path,
    )

    result = recover_interrupted_promotion(
        current_champion=_champion(),
        promotion_request=_request(),
        audit_path=audit_path,
        recovery_path=recovery_path,
    )

    assert result[field] is False
