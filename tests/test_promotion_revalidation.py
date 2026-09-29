from copy import deepcopy

import pytest

from python.champion_config_store import (
    build_champion_config,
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
from python.promotion_request import (
    PROMOTION_REQUEST_STATUS_AUTHORIZED,
    PROMOTION_REQUEST_VERSION,
)
from python.promotion_revalidation import (
    PROMOTION_REVALIDATION_VERSION,
    PromotionRevalidationError,
    revalidate_promotion_request,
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

    from python.champion_config_store import (
        build_parameter_fingerprint,
    )

    return {
        "request_id": "promotion_request_test_001",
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
            champion[
                "parameters_fingerprint"
            ]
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


def _run(
    *,
    experiment=None,
    proposal=None,
    champion=None,
    request=None,
):
    return revalidate_promotion_request(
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
        champion_config=(
            _champion()
            if champion is None
            else champion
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


def test_valid_accepted_experiment_is_ready():
    result = _run()

    assert (
        result[
            "ready_for_promotion_transaction"
        ]
        is True
    )

    assert (
        result["experiment_accepted"]
        is True
    )

    assert (
        result["proposal_accepted"]
        is True
    )

    assert (
        result["manual_approval_verified"]
        is True
    )

    assert (
        result["champion_identity_verified"]
        is True
    )

    assert (
        result["candidate_identity_verified"]
        is True
    )

    assert (
        result["parameter_snapshots_verified"]
        is True
    )

    assert (
        result["safety_boundaries_verified"]
        is True
    )


def test_rejected_experiment_fails_closed():
    experiment = _experiment()
    experiment["decision"] = "REJECTED"

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            experiment=experiment
        )


def test_undecided_experiment_fails_closed():
    experiment = _experiment()
    experiment["status"] = "EVALUATION_READY"

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            experiment=experiment
        )


def test_wrong_promotion_status_fails_closed():
    experiment = _experiment()
    experiment["promotion_status"] = (
        "NOT_APPLICABLE"
    )

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            experiment=experiment
        )


def test_proposal_must_still_be_accepted():
    proposal = _proposal()
    proposal["status"] = "REJECTED"

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            proposal=proposal
        )


@pytest.mark.parametrize(
    ("source", "field", "value"),
    [
        ("experiment", "test_id", "wrong_test"),
        ("experiment", "proposal_id", "wrong_proposal"),
        ("proposal", "test_id", "wrong_test"),
        ("proposal", "proposal_id", "wrong_proposal"),
    ],
)
def test_identity_mismatch_fails_closed(
    source,
    field,
    value,
):
    experiment = _experiment()
    proposal = _proposal()

    if source == "experiment":
        experiment[field] = value
    else:
        proposal[field] = value

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            experiment=experiment,
            proposal=proposal,
        )


def test_request_champion_must_match_canonical_champion():
    request = _request()
    request["from_champion_version"] = (
        "strategy_13"
    )

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            request=request
        )


def test_experiment_champion_must_match_canonical():
    experiment = _experiment()
    experiment["champion_version"] = (
        "strategy_13"
    )

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            experiment=experiment
        )


def test_proposal_champion_must_match_canonical():
    proposal = _proposal()
    proposal["champion_version"] = (
        "strategy_13"
    )

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            proposal=proposal
        )


def test_candidate_version_must_match_experiment():
    experiment = _experiment()
    experiment["challenger_version"] = (
        "different_candidate"
    )

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            experiment=experiment
        )


def test_candidate_version_must_match_proposal():
    proposal = _proposal()

    proposal[
        "proposed_challenger_version"
    ] = "different_candidate"

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            proposal=proposal
        )


def test_champion_parameters_must_match():
    experiment = _experiment()

    experiment["champion_parameters"][
        "score_threshold"
    ] = 70

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            experiment=experiment
        )


def test_candidate_parameters_must_match_experiment():
    experiment = _experiment()

    experiment["challenger_parameters"][
        "score_threshold"
    ] = 75

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            experiment=experiment
        )


def test_proposal_candidate_parameters_must_match():
    proposal = _proposal()

    proposal["proposed_parameters"][
        "score_threshold"
    ] = 75

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            proposal=proposal
        )


def test_champion_fingerprint_must_match():
    request = _request()

    request[
        "from_parameters_fingerprint"
    ] = "0" * 64

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            request=request
        )


def test_candidate_fingerprint_must_match():
    request = _request()

    request[
        "candidate_parameters_fingerprint"
    ] = "0" * 64

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            request=request
        )


def test_manual_approval_must_still_be_present():
    request = _request()

    request[
        "manual_approval_received"
    ] = False

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            request=request
        )


def test_request_must_require_manual_execution():
    request = _request()

    request[
        "requires_manual_execution"
    ] = False

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            request=request
        )


def test_request_cannot_enable_automatic_execution():
    request = _request()

    request[
        "automatic_execution"
    ] = True

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            request=request
        )


@pytest.mark.parametrize(
    "field",
    [
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
        "champion_mutation_performed",
        "transaction_executed",
        "rollback_executed",
    ],
)
def test_request_safety_flags_must_remain_false(
    field,
):
    request = _request()
    request[field] = True

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            request=request
        )


def test_experiment_cannot_enable_automatic_promotion():
    experiment = _experiment()

    experiment[
        "automatic_promotion_allowed"
    ] = True

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            experiment=experiment
        )


def test_proposal_cannot_enable_automatic_promotion():
    proposal = _proposal()

    proposal[
        "automatic_promotion_allowed"
    ] = True

    with pytest.raises(
        PromotionRevalidationError
    ):
        _run(
            proposal=proposal
        )


def test_revalidation_performs_no_mutation():
    result = _run()

    assert (
        result[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )

    assert (
        result[
            "unattended_promotion_allowed"
        ]
        is False
    )

    assert (
        result[
            "real_money_execution_allowed"
        ]
        is False
    )

    assert (
        result[
            "automatic_rollback_allowed"
        ]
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

    assert (
        result["rollback_executed"]
        is False
    )


def test_inputs_are_not_modified():
    experiment = _experiment()
    proposal = _proposal()
    champion = _champion()
    request = _request()

    experiment_before = deepcopy(
        experiment
    )
    proposal_before = deepcopy(
        proposal
    )
    champion_before = deepcopy(
        champion
    )
    request_before = deepcopy(
        request
    )

    _run(
        experiment=experiment,
        proposal=proposal,
        champion=champion,
        request=request,
    )

    assert experiment == experiment_before
    assert proposal == proposal_before
    assert champion == champion_before
    assert request == request_before