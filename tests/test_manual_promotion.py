from python.experiment_contract import (
    DECISION_ACCEPTED,
    DECISION_REJECTED,
    PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION,
    PROMOTION_STATUS_PENDING_MANUAL,
    TEST_STATUS_DECIDED,
)

from python.manual_promotion import (
    MANUAL_PROMOTION_GATE_VERSION,
    evaluate_manual_promotion_gate,
)


def _result():
    return {
        "test_id": "test_001",
        "proposal_id": "proposal_001",
        "status": TEST_STATUS_DECIDED,
        "decision": DECISION_ACCEPTED,
        "promotion_status": (
            PROMOTION_STATUS_PENDING_MANUAL
        ),
        "automatic_promotion_allowed": False,
        "champion_version": "strategy_14",
        "challenger_version": (
            "strategy_14_candidate"
        ),
        "champion_parameters": {
            "score_threshold": 65,
            "stop_loss_pct": 7.5,
            "take_profit_pct": 20.0,
        },
        "challenger_parameters": {
            "score_threshold": 70,
            "stop_loss_pct": 7.5,
            "take_profit_pct": 20.0,
        },
    }


def _proposal():
    return {
        "proposal_id": "proposal_001",
        "status": (
            PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION
        ),
        "automatic_promotion_allowed": False,
        "champion_version": "strategy_14",
        "proposed_challenger_version": (
            "strategy_14_candidate"
        ),
        "current_parameters": {
            "score_threshold": 65,
            "stop_loss_pct": 7.5,
            "take_profit_pct": 20.0,
        },
        "proposed_parameters": {
            "score_threshold": 70,
        },
    }


def _evaluate(
    result=None,
    proposal=None,
    **overrides,
):
    arguments = {
        "experiment_result": (
            result
            if result is not None
            else _result()
        ),
        "proposal": (
            proposal
            if proposal is not None
            else _proposal()
        ),
        "current_champion_version": (
            "strategy_14"
        ),
        "requested_test_id": "test_001",
        "requested_proposal_id": (
            "proposal_001"
        ),
        "manual_approval": True,
    }

    arguments.update(
        overrides
    )

    return (
        evaluate_manual_promotion_gate(
            **arguments
        )
    )


def test_valid_manual_approval_authorizes_plan():
    gate = _evaluate()

    assert (
        gate["gate_version"]
        == MANUAL_PROMOTION_GATE_VERSION
    )

    assert (
        gate[
            "authorized_for_manual_promotion"
        ]
        is True
    )

    assert gate["reasons"] == []

    assert (
        gate["promotion_plan"][
            "candidate_version"
        ]
        == "strategy_14_candidate"
    )

    assert (
        gate["promotion_plan"][
            "candidate_parameters"
        ]["score_threshold"]
        == 70
    )

    assert (
        gate["promotion_plan"][
            "requires_manual_execution"
        ]
        is True
    )

    assert (
        gate["promotion_plan"][
            "automatic_execution"
        ]
        is False
    )


def test_manual_approval_is_required():
    gate = _evaluate(
        manual_approval=False
    )

    assert (
        gate[
            "authorized_for_manual_promotion"
        ]
        is False
    )

    assert (
        "manual_approval_required"
        in gate["reasons"]
    )


def test_rejected_experiment_cannot_pass_gate():
    result = _result()

    result["decision"] = (
        DECISION_REJECTED
    )

    gate = _evaluate(
        result=result
    )

    assert (
        gate[
            "authorized_for_manual_promotion"
        ]
        is False
    )

    assert (
        "experiment_not_accepted"
        in gate["reasons"]
    )


def test_undecided_experiment_cannot_pass_gate():
    result = _result()

    result["status"] = (
        "EVALUATION_READY"
    )

    gate = _evaluate(
        result=result
    )

    assert (
        gate[
            "authorized_for_manual_promotion"
        ]
        is False
    )

    assert (
        "experiment_not_decided"
        in gate["reasons"]
    )


def test_wrong_promotion_status_cannot_pass_gate():
    result = _result()

    result["promotion_status"] = (
        "NOT_APPLICABLE"
    )

    gate = _evaluate(
        result=result
    )

    assert (
        gate[
            "authorized_for_manual_promotion"
        ]
        is False
    )

    assert (
        "promotion_not_pending_manual"
        in gate["reasons"]
    )


def test_unsafe_automatic_promotion_flag_fails_closed():
    result = _result()

    result[
        "automatic_promotion_allowed"
    ] = True

    gate = _evaluate(
        result=result
    )

    assert (
        gate[
            "authorized_for_manual_promotion"
        ]
        is False
    )

    assert (
        "unsafe_experiment_promotion_flag"
        in gate["reasons"]
    )


def test_proposal_must_be_pending_manual_promotion():
    proposal = _proposal()

    proposal["status"] = "PROPOSED"

    gate = _evaluate(
        proposal=proposal
    )

    assert (
        gate[
            "authorized_for_manual_promotion"
        ]
        is False
    )

    assert (
        "proposal_not_pending_manual_promotion"
        in gate["reasons"]
    )


def test_requested_ids_must_match_exactly():
    gate = _evaluate(
        requested_test_id="wrong_test",
        requested_proposal_id=(
            "wrong_proposal"
        ),
    )

    assert (
        gate[
            "authorized_for_manual_promotion"
        ]
        is False
    )

    assert (
        "test_id_mismatch"
        in gate["reasons"]
    )

    assert (
        "proposal_id_mismatch"
        in gate["reasons"]
    )


def test_current_champion_must_match_tested_champion():
    gate = _evaluate(
        current_champion_version=(
            "strategy_15"
        )
    )

    assert (
        gate[
            "authorized_for_manual_promotion"
        ]
        is False
    )

    assert (
        "champion_version_mismatch"
        in gate["reasons"]
    )


def test_candidate_parameters_must_match_proposal():
    result = _result()

    result[
        "challenger_parameters"
    ]["score_threshold"] = 75

    gate = _evaluate(
        result=result
    )

    assert (
        gate[
            "authorized_for_manual_promotion"
        ]
        is False
    )

    assert (
        "candidate_parameters_do_not_"
        "match_proposal"
        in gate["reasons"]
    )


def test_gate_never_enables_automatic_or_real_execution():
    gate = _evaluate()

    assert (
        gate[
            "automatic_promotion_allowed"
        ]
        is False
    )

    assert (
        gate[
            "experiment_can_mutate_champion"
        ]
        is False
    )

    assert (
        gate[
            "real_money_execution_allowed"
        ]
        is False
    )
