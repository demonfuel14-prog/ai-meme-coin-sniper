from copy import deepcopy

from python import promotion_revalidation
from python.experiment_contract import (
    DECISION_ACCEPTED,
    PROMOTION_STATUS_PENDING_MANUAL,
    PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION,
    TEST_STATUS_DECIDED,
)
from python.promotion_request import (
    PROMOTION_REQUEST_STATUS_AUTHORIZED,
    PROMOTION_REQUEST_STATUS_BLOCKED,
)
from python.promotion_revalidation import (
    PROMOTION_REVALIDATION_VERSION,
    REVALIDATION_STATUS_BLOCKED,
    REVALIDATION_STATUS_READY,
    evaluate_revalidated_promotion_request,
    revalidate_accepted_experiment,
)


CHAMPION_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}

CHALLENGER_PARAMETERS = {
    "score_threshold": 70,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def _summary(pnls):
    closed_trades = [
        {
            "realized_pnl_usd": float(pnl)
        }
        for pnl in pnls
    ]

    wins = sum(
        pnl > 0
        for pnl in pnls
    )

    gross_profit = sum(
        pnl
        for pnl in pnls
        if pnl > 0
    )

    gross_loss = abs(
        sum(
            pnl
            for pnl in pnls
            if pnl < 0
        )
    )

    return {
        "closed_trades": closed_trades,
        "total_pnl": float(
            sum(pnls)
        ),
        "win_rate": (
            wins
            / len(pnls)
            * 100.0
        ),
        "profit_factor": (
            gross_profit
            / gross_loss
            if gross_loss > 0
            else 0.0
        ),
    }


def _champion_summary():
    return _summary(
        [
            1.0,
            -1.0,
            1.0,
            -1.0,
            1.0,
            -1.0,
            1.0,
            -1.0,
            1.0,
            -1.0,
        ]
    )


def _challenger_summary():
    return _summary(
        [
            2.0,
            -0.5,
            2.0,
            -0.5,
            2.0,
            -0.5,
            2.0,
            -0.5,
            2.0,
            -0.5,
        ]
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
        "automatic_promotion_allowed": False,
        "fair_comparison": True,
        "champion_version": "strategy_14",
        "challenger_version": (
            "strategy_14_candidate"
        ),
        "champion_parameters": dict(
            CHAMPION_PARAMETERS
        ),
        "challenger_parameters": dict(
            CHALLENGER_PARAMETERS
        ),
        "observation_sample": {
            "observations": 100,
            "minimum_observations": 100,
            "sample_frozen": True,
        },
        "draining": {
            "completed_at": (
                "2026-09-29T00:00:00+00:00"
            ),
            "champion_open_positions": 0,
            "challenger_open_positions": 0,
        },
        "evidence_requirements": {
            "ready": True,
        },
        "test_champion_summary": (
            _champion_summary()
        ),
        "challenger_summary": (
            _challenger_summary()
        ),
    }


def _proposal():
    return {
        "proposal_id": "proposal_001",
        "status": (
            PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION
        ),
        "decision": DECISION_ACCEPTED,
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
        "request_id": "promotion_request_test",
        "status": (
            PROMOTION_REQUEST_STATUS_AUTHORIZED
        ),
        "test_id": "test_001",
        "proposal_id": "proposal_001",
        "from_champion_version": "strategy_14",
        "candidate_version": (
            "strategy_14_candidate"
        ),
        "from_parameters": dict(
            CHAMPION_PARAMETERS
        ),
        "candidate_parameters": dict(
            CHALLENGER_PARAMETERS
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


def _revalidate(
    experiment=None,
    proposal=None,
    request=None,
):
    return revalidate_accepted_experiment(
        experiment_result=(
            _experiment()
            if experiment is None
            else experiment
        ),
        proposal=(
            _proposal()
            if proposal is None
            else proposal
        ),
        promotion_request=(
            _request()
            if request is None
            else request
        ),
    )


def test_revalidation_version_is_frozen():
    assert (
        PROMOTION_REVALIDATION_VERSION
        == "promotion_revalidation_v1"
    )


def test_valid_accepted_experiment_revalidates():
    result = _revalidate()

    assert result["ready"] is True

    assert (
        result["status"]
        == REVALIDATION_STATUS_READY
    )

    assert result["reasons"] == []

    assert (
        result[
            "recomputed_evidence_requirements"
        ]["ready"]
        is True
    )

    assert (
        result[
            "recomputed_final_decision"
        ]["decision_ready"]
        is True
    )

    assert (
        result[
            "recomputed_final_decision"
        ]["decision"]
        == DECISION_ACCEPTED
    )

    assert (
        result[
            "recomputed_final_decision"
        ]["automatic_promotion_allowed"]
        is False
    )

    assert (
        result["stale_champion_checked"]
        is False
    )

    assert (
        result[
            "champion_mutation_performed"
        ]
        is False
    )

    assert (
        result["transaction_executed"]
        is False
    )


def test_rejected_experiment_is_blocked():
    experiment = _experiment()

    experiment["decision"] = "REJECTED"

    result = _revalidate(
        experiment=experiment
    )

    assert result["ready"] is False

    assert (
        "experiment_not_accepted"
        in result["reasons"]
    )


def test_wrong_promotion_status_is_blocked():
    experiment = _experiment()

    experiment[
        "promotion_status"
    ] = "NOT_APPLICABLE"

    result = _revalidate(
        experiment=experiment
    )

    assert result["ready"] is False

    assert (
        "promotion_not_pending_manual"
        in result["reasons"]
    )


def test_unfrozen_sample_is_blocked():
    experiment = _experiment()

    experiment[
        "observation_sample"
    ]["sample_frozen"] = False

    result = _revalidate(
        experiment=experiment
    )

    assert result["ready"] is False

    assert (
        "recomputed_evidence_not_ready"
        in result["reasons"]
    )


def test_insufficient_observations_are_blocked():
    experiment = _experiment()

    experiment[
        "observation_sample"
    ]["observations"] = 99

    result = _revalidate(
        experiment=experiment
    )

    assert result["ready"] is False

    evidence = result[
        "recomputed_evidence_requirements"
    ]

    assert (
        "minimum_observations_not_met"
        in evidence["blocking_reasons"]
    )


def test_incomplete_drain_is_blocked():
    experiment = _experiment()

    experiment[
        "draining"
    ]["champion_open_positions"] = 1

    result = _revalidate(
        experiment=experiment
    )

    assert result["ready"] is False

    evidence = result[
        "recomputed_evidence_requirements"
    ]

    assert (
        "drain_not_complete"
        in evidence["blocking_reasons"]
    )


def test_stored_evidence_must_still_be_ready():
    experiment = _experiment()

    experiment[
        "evidence_requirements"
    ]["ready"] = False

    result = _revalidate(
        experiment=experiment
    )

    assert result["ready"] is False

    assert (
        "stored_evidence_not_ready"
        in result["reasons"]
    )


def test_test_identity_mismatch_is_blocked():
    request = _request()

    request["test_id"] = "wrong_test"

    result = _revalidate(
        request=request
    )

    assert result["ready"] is False

    assert (
        "test_id_mismatch"
        in result["reasons"]
    )


def test_proposal_identity_mismatch_is_blocked():
    request = _request()

    request[
        "proposal_id"
    ] = "wrong_proposal"

    result = _revalidate(
        request=request
    )

    assert result["ready"] is False

    assert (
        "proposal_id_mismatch"
        in result["reasons"]
    )


def test_challenger_identity_mismatch_is_blocked():
    request = _request()

    request[
        "candidate_version"
    ] = "wrong_candidate"

    result = _revalidate(
        request=request
    )

    assert result["ready"] is False

    assert (
        "challenger_identity_mismatch"
        in result["reasons"]
    )


def test_candidate_parameter_mismatch_is_blocked():
    request = _request()

    request[
        "candidate_parameters"
    ]["score_threshold"] = 75

    result = _revalidate(
        request=request
    )

    assert result["ready"] is False

    assert (
        "candidate_parameter_mismatch"
        in result["reasons"]
    )


def test_unsafe_request_flag_is_blocked():
    request = _request()

    request[
        "automatic_champion_promotion_allowed"
    ] = True

    result = _revalidate(
        request=request
    )

    assert result["ready"] is False

    assert (
        "unsafe_request_field:"
        "automatic_champion_promotion_allowed"
        in result["reasons"]
    )


def test_recomputed_rejection_overrides_stored_acceptance():
    experiment = _experiment()

    experiment[
        "challenger_summary"
    ] = _summary(
        [
            -2.0,
            0.5,
            -2.0,
            0.5,
            -2.0,
            0.5,
            -2.0,
            0.5,
            -2.0,
            0.5,
        ]
    )

    result = _revalidate(
        experiment=experiment
    )

    assert result["ready"] is False

    assert (
        result[
            "recomputed_final_decision"
        ]["decision"]
        == "REJECTED"
    )

    assert (
        "recomputed_decision_not_accepted"
        in result["reasons"]
    )


def test_inputs_are_not_mutated():
    experiment = _experiment()
    proposal = _proposal()
    request = _request()

    experiment_before = deepcopy(
        experiment
    )
    proposal_before = deepcopy(
        proposal
    )
    request_before = deepcopy(
        request
    )

    _revalidate(
        experiment=experiment,
        proposal=proposal,
        request=request,
    )

    assert experiment == experiment_before
    assert proposal == proposal_before
    assert request == request_before


def test_wrapper_keeps_revalidated_request(
    monkeypatch,
):
    initial = {
        "request_ready": True,
        "status": (
            PROMOTION_REQUEST_STATUS_AUTHORIZED
        ),
        "reasons": [],
        "promotion_request": _request(),
    }

    monkeypatch.setattr(
        promotion_revalidation,
        "evaluate_promotion_request",
        lambda **kwargs: deepcopy(initial),
    )

    result = (
        evaluate_revalidated_promotion_request(
            experiment_result=_experiment(),
            proposal=_proposal(),
            champion_config={},
            requested_test_id="test_001",
            requested_proposal_id=(
                "proposal_001"
            ),
            manual_approval=True,
        )
    )

    assert result["request_ready"] is True

    assert (
        result[
            "experiment_revalidation"
        ]["ready"]
        is True
    )

    request = result[
        "promotion_request"
    ]

    assert (
        request[
            "experiment_revalidated"
        ]
        is True
    )

    assert (
        request[
            "experiment_revalidation_version"
        ]
        == PROMOTION_REVALIDATION_VERSION
    )

    assert (
        request[
            "stale_champion_checked"
        ]
        is False
    )

    assert (
        request[
            "champion_mutation_performed"
        ]
        is False
    )

    assert (
        request["transaction_executed"]
        is False
    )


def test_wrapper_strips_request_when_revalidation_fails(
    monkeypatch,
):
    initial = {
        "request_ready": True,
        "status": (
            PROMOTION_REQUEST_STATUS_AUTHORIZED
        ),
        "reasons": [],
        "promotion_request": _request(),
    }

    monkeypatch.setattr(
        promotion_revalidation,
        "evaluate_promotion_request",
        lambda **kwargs: deepcopy(initial),
    )

    experiment = _experiment()

    experiment[
        "observation_sample"
    ]["observations"] = 99

    result = (
        evaluate_revalidated_promotion_request(
            experiment_result=experiment,
            proposal=_proposal(),
            champion_config={},
            requested_test_id="test_001",
            requested_proposal_id=(
                "proposal_001"
            ),
            manual_approval=True,
        )
    )

    assert result["request_ready"] is False

    assert (
        result["status"]
        == PROMOTION_REQUEST_STATUS_BLOCKED
    )

    assert (
        result["promotion_request"]
        is None
    )

    assert (
        result[
            "experiment_revalidation"
        ]["ready"]
        is False
    )


def test_wrapper_preserves_initial_block(
    monkeypatch,
):
    initial = {
        "request_ready": False,
        "status": (
            PROMOTION_REQUEST_STATUS_BLOCKED
        ),
        "reasons": [
            "manual_approval_required"
        ],
        "promotion_request": None,
    }

    monkeypatch.setattr(
        promotion_revalidation,
        "evaluate_promotion_request",
        lambda **kwargs: deepcopy(initial),
    )

    result = (
        evaluate_revalidated_promotion_request(
            experiment_result=_experiment(),
            proposal=_proposal(),
            champion_config={},
            requested_test_id="test_001",
            requested_proposal_id=(
                "proposal_001"
            ),
            manual_approval=False,
        )
    )

    assert result["request_ready"] is False

    assert (
        result["promotion_request"]
        is None
    )

    assert (
        result[
            "experiment_revalidation"
        ]["ready"]
        is False
    )


def test_step5_does_not_claim_stale_champion_check():
    result = _revalidate()

    assert result["ready"] is True

    assert (
        result["stale_champion_checked"]
        is False
    )