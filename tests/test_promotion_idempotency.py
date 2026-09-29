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
    PROMOTION_TX_RECOVERY_REQUIRED,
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
    append_promotion_audit_record,
    load_promotion_audit_history,
)
from python.promotion_idempotency import (
    IDEMPOTENCY_STATUS_NEW,
    IDEMPOTENCY_STATUS_REPLAY,
    PROMOTION_IDEMPOTENCY_VERSION,
    PromotionIdempotencyError,
    evaluate_promotion_idempotency,
)
from python.promotion_request import (
    PROMOTION_REQUEST_STATUS_AUTHORIZED,
    PROMOTION_REQUEST_VERSION,
)
from python.champion_promotion_transaction import (
    PromotionTransactionError,
    execute_atomic_champion_promotion,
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
    return {
        "request_id": (
            "promotion_request_test_001"
        ),
        "request_version": (
            PROMOTION_REQUEST_VERSION
        ),
        "status": (
            PROMOTION_REQUEST_STATUS_AUTHORIZED
        ),
        "test_id": "test_001",
        "proposal_id": "proposal_001",
        "from_champion_version": (
            "strategy_14"
        ),
        "candidate_version": (
            "strategy_14_candidate"
        ),
        "from_parameters": dict(
            CHAMPION_PARAMETERS
        ),
        "candidate_parameters": dict(
            CANDIDATE_PARAMETERS
        ),
        "from_parameters_fingerprint": (
            build_parameter_fingerprint(
                CHAMPION_PARAMETERS
            )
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


def _write_completed_audit(
    path,
):
    return append_promotion_audit_record(
        previous_champion=_champion(),
        new_champion=_candidate(),
        promotion_request=_request(),
        path=path,
        recorded_at=(
            "2026-09-29T14:00:00+00:00"
        ),
    )


def test_idempotency_version_is_frozen():
    assert (
        PROMOTION_IDEMPOTENCY_VERSION
        == "promotion_idempotency_v1"
    )


def test_new_request_may_continue(
    tmp_path,
):
    audit_path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    result = evaluate_promotion_idempotency(
        current_champion=_champion(),
        promotion_request=_request(),
        audit_path=audit_path,
    )

    assert (
        result["status"]
        == IDEMPOTENCY_STATUS_NEW
    )

    assert (
        result["idempotent_replay"]
        is False
    )

    assert (
        result["promotion_may_continue"]
        is True
    )

    assert (
        result["champion_mutation_performed"]
        is False
    )


def test_exact_completed_request_is_replay(
    tmp_path,
):
    audit_path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    record = _write_completed_audit(
        audit_path
    )

    result = evaluate_promotion_idempotency(
        current_champion=_candidate(),
        promotion_request=_request(),
        audit_path=audit_path,
    )

    assert (
        result["status"]
        == IDEMPOTENCY_STATUS_REPLAY
    )

    assert (
        result["idempotent_replay"]
        is True
    )

    assert (
        result["promotion_may_continue"]
        is False
    )

    assert (
        result["audit_record"]
        == record
    )

    assert (
        result["transaction_executed"]
        is False
    )


def test_reused_request_id_with_changed_candidate_fails(
    tmp_path,
):
    audit_path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    _write_completed_audit(
        audit_path
    )

    request = _request()

    request[
        "candidate_parameters"
    ][
        "score_threshold"
    ] = 75

    request[
        "candidate_parameters_fingerprint"
    ] = build_parameter_fingerprint(
        request[
            "candidate_parameters"
        ]
    )

    with pytest.raises(
        PromotionIdempotencyError
    ):
        evaluate_promotion_idempotency(
            current_champion=_candidate(),
            promotion_request=request,
            audit_path=audit_path,
        )


def test_audited_promotion_requires_current_target(
    tmp_path,
):
    audit_path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    _write_completed_audit(
        audit_path
    )

    with pytest.raises(
        PromotionIdempotencyError
    ):
        evaluate_promotion_idempotency(
            current_champion=_champion(),
            promotion_request=_request(),
            audit_path=audit_path,
        )


def test_unsafe_retry_fails_closed(
    tmp_path,
):
    audit_path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    _write_completed_audit(
        audit_path
    )

    request = _request()

    request[
        "automatic_execution"
    ] = True

    with pytest.raises(
        PromotionIdempotencyError
    ):
        evaluate_promotion_idempotency(
            current_champion=_candidate(),
            promotion_request=request,
            audit_path=audit_path,
        )


def test_idempotency_inputs_are_not_mutated(
    tmp_path,
):
    audit_path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    _write_completed_audit(
        audit_path
    )

    champion = _candidate()
    request = _request()

    champion_before = deepcopy(
        champion
    )

    request_before = deepcopy(
        request
    )

    evaluate_promotion_idempotency(
        current_champion=champion,
        promotion_request=request,
        audit_path=audit_path,
    )

    assert champion == champion_before
    assert request == request_before


def test_second_transaction_is_noop_replay(
    tmp_path,
    monkeypatch,
):
    champion_path = (
        tmp_path
        / "champion_config.json"
    )

    audit_path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    initialize_champion_config(
        "strategy_14",
        CHAMPION_PARAMETERS,
        path=champion_path,
    )

    first = execute_atomic_champion_promotion(
        experiment_result=_experiment(),
        proposal=_proposal(),
        promotion_request=_request(),
        champion_path=champion_path,
        audit_path=audit_path,
    )

    assert (
        first["status"]
        == PROMOTION_TX_COMPLETED
    )

    assert (
        first["idempotent_replay"]
        is False
    )

    champion_before_retry = (
        champion_path.read_bytes()
    )

    audit_before_retry = (
        audit_path.read_bytes()
    )

    history_before_retry = (
        load_promotion_audit_history(
            audit_path
        )
    )

    assert len(
        history_before_retry
    ) == 1

    def forbidden_write(
        *args,
        **kwargs,
    ):
        raise AssertionError(
            "Idempotent replay attempted "
            "a persistence write."
        )

    monkeypatch.setattr(
        transaction_module,
        "replace_champion_config_atomically",
        forbidden_write,
    )

    monkeypatch.setattr(
        transaction_module,
        "append_promotion_audit_record",
        forbidden_write,
    )

    second = execute_atomic_champion_promotion(
        experiment_result=_experiment(),
        proposal=_proposal(),
        promotion_request=_request(),
        champion_path=champion_path,
        audit_path=audit_path,
    )

    assert (
        second["status"]
        == PROMOTION_TX_COMPLETED
    )

    assert (
        second["idempotent_replay"]
        is True
    )

    assert (
        second["transaction_executed"]
        is False
    )

    assert (
        second["champion_mutation_performed"]
        is False
    )

    assert (
        second["audit_recorded"]
        is True
    )

    assert (
        second["audit_record_appended"]
        is False
    )

    assert (
        second["rollback_executed"]
        is False
    )

    assert (
        champion_path.read_bytes()
        == champion_before_retry
    )

    assert (
        audit_path.read_bytes()
        == audit_before_retry
    )

    assert len(
        load_promotion_audit_history(
            audit_path
        )
    ) == 1

    assert (
        load_champion_config(
            champion_path
        )[
            "champion_version"
        ]
        == "strategy_14_candidate"
    )


def test_retry_conflict_returns_recovery_required(
    tmp_path,
):
    champion_path = (
        tmp_path
        / "champion_config.json"
    )

    audit_path = (
        tmp_path
        / "promotion_audit_history.json"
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
    )

    request = _request()

    request[
        "candidate_parameters"
    ][
        "score_threshold"
    ] = 75

    request[
        "candidate_parameters_fingerprint"
    ] = build_parameter_fingerprint(
        request[
            "candidate_parameters"
        ]
    )

    with pytest.raises(
        PromotionTransactionError
    ) as exc_info:
        execute_atomic_champion_promotion(
            experiment_result=_experiment(),
            proposal=_proposal(),
            promotion_request=request,
            champion_path=champion_path,
            audit_path=audit_path,
        )

    assert (
        exc_info.value.status
        == PROMOTION_TX_RECOVERY_REQUIRED
    )


@pytest.mark.parametrize(
    "field",
    [
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
    ],
)
def test_replay_keeps_safety_boundaries_locked(
    tmp_path,
    field,
):
    champion_path = (
        tmp_path
        / "champion_config.json"
    )

    audit_path = (
        tmp_path
        / "promotion_audit_history.json"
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
    )

    result = execute_atomic_champion_promotion(
        experiment_result=_experiment(),
        proposal=_proposal(),
        promotion_request=_request(),
        champion_path=champion_path,
        audit_path=audit_path,
    )

    assert result[field] is False
