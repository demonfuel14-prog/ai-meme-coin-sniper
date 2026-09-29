from copy import deepcopy

import pytest

from python import promotion_request
from python.champion_config_store import (
    build_champion_config,
)
from python.manual_promotion import (
    MANUAL_PROMOTION_GATE_VERSION,
)
from python.promotion_request import (
    PROMOTION_REQUEST_STATUS_AUTHORIZED,
    PROMOTION_REQUEST_STATUS_BLOCKED,
    PROMOTION_REQUEST_VERSION,
    PromotionRequestError,
    evaluate_promotion_request,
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


def _champion_config():
    return build_champion_config(
        "strategy_14",
        CHAMPION_PARAMETERS,
    )


def _authorized_gate_result():
    return {
        "gate_version": (
            MANUAL_PROMOTION_GATE_VERSION
        ),
        "authorized_for_manual_promotion": True,
        "manual_approval_required": True,
        "manual_approval_received": True,
        "automatic_promotion_allowed": False,
        "experiment_can_mutate_champion": False,
        "real_money_execution_allowed": False,
        "reasons": [],
        "promotion_plan": {
            "test_id": "test_001",
            "proposal_id": "proposal_001",
            "from_champion_version": (
                "strategy_14"
            ),
            "candidate_version": (
                "strategy_14_candidate"
            ),
            "candidate_parameters": dict(
                CANDIDATE_PARAMETERS
            ),
            "requires_manual_execution": True,
            "automatic_execution": False,
        },
    }


def _blocked_gate_result():
    result = _authorized_gate_result()

    result[
        "authorized_for_manual_promotion"
    ] = False

    result[
        "manual_approval_received"
    ] = False

    result["reasons"] = [
        "manual_approval_required"
    ]

    result["promotion_plan"] = None

    return result


def _evaluate(
    monkeypatch,
    gate_result,
    *,
    champion_config=None,
    manual_approval=True,
):
    captured = {}

    def fake_gate(
        *,
        experiment_result,
        proposal,
        current_champion_version,
        requested_test_id,
        requested_proposal_id,
        manual_approval,
    ):
        captured.update(
            {
                "experiment_result": (
                    experiment_result
                ),
                "proposal": proposal,
                "current_champion_version": (
                    current_champion_version
                ),
                "requested_test_id": (
                    requested_test_id
                ),
                "requested_proposal_id": (
                    requested_proposal_id
                ),
                "manual_approval": (
                    manual_approval
                ),
            }
        )

        return deepcopy(
            gate_result
        )

    monkeypatch.setattr(
        promotion_request,
        "evaluate_manual_promotion_gate",
        fake_gate,
    )

    experiment_result = {
        "source": "experiment"
    }

    proposal = {
        "source": "proposal"
    }

    if champion_config is None:
        champion_config = (
            _champion_config()
        )

    result = evaluate_promotion_request(
        experiment_result=experiment_result,
        proposal=proposal,
        champion_config=champion_config,
        requested_test_id="test_001",
        requested_proposal_id=(
            "proposal_001"
        ),
        manual_approval=manual_approval,
    )

    return (
        result,
        captured,
        experiment_result,
        proposal,
        champion_config,
    )


def test_request_version_is_frozen():
    assert (
        PROMOTION_REQUEST_VERSION
        == "promotion_request_v1"
    )


def test_authorized_gate_builds_request(
    monkeypatch,
):
    result, captured, _, _, _ = (
        _evaluate(
            monkeypatch,
            _authorized_gate_result(),
        )
    )

    assert result["request_ready"] is True

    assert (
        result["status"]
        == PROMOTION_REQUEST_STATUS_AUTHORIZED
    )

    assert (
        result[
            "manual_authorization_verified"
        ]
        is True
    )

    request = result[
        "promotion_request"
    ]

    assert request is not None

    assert (
        request["from_champion_version"]
        == "strategy_14"
    )

    assert (
        request["candidate_version"]
        == "strategy_14_candidate"
    )

    assert (
        request["from_parameters"]
        == CHAMPION_PARAMETERS
    )

    assert (
        request["candidate_parameters"]
        == CANDIDATE_PARAMETERS
    )

    assert (
        captured[
            "current_champion_version"
        ]
        == "strategy_14"
    )

    assert (
        captured["requested_test_id"]
        == "test_001"
    )

    assert (
        captured["requested_proposal_id"]
        == "proposal_001"
    )

    assert (
        captured["manual_approval"]
        is True
    )
    assert request["target_champion_version"] == "strategy_15"


def test_blocked_gate_creates_no_request(
    monkeypatch,
):
    result, _, _, _, _ = (
        _evaluate(
            monkeypatch,
            _blocked_gate_result(),
            manual_approval=False,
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
            "champion_mutation_performed"
        ]
        is False
    )

    assert (
        result["transaction_executed"]
        is False
    )


def test_request_is_bound_to_canonical_champion(
    monkeypatch,
):
    gate = _authorized_gate_result()

    gate["promotion_plan"][
        "from_champion_version"
    ] = "strategy_13"

    with pytest.raises(
        PromotionRequestError
    ):
        _evaluate(
            monkeypatch,
            gate,
        )


def test_request_is_bound_to_test_id(
    monkeypatch,
):
    gate = _authorized_gate_result()

    gate["promotion_plan"][
        "test_id"
    ] = "different_test"

    with pytest.raises(
        PromotionRequestError
    ):
        _evaluate(
            monkeypatch,
            gate,
        )


def test_request_is_bound_to_proposal_id(
    monkeypatch,
):
    gate = _authorized_gate_result()

    gate["promotion_plan"][
        "proposal_id"
    ] = "different_proposal"

    with pytest.raises(
        PromotionRequestError
    ):
        _evaluate(
            monkeypatch,
            gate,
        )


def test_candidate_must_differ_from_champion(
    monkeypatch,
):
    gate = _authorized_gate_result()

    gate["promotion_plan"][
        "candidate_version"
    ] = "strategy_14"

    with pytest.raises(
        PromotionRequestError
    ):
        _evaluate(
            monkeypatch,
            gate,
        )


def test_candidate_parameters_must_be_complete(
    monkeypatch,
):
    gate = _authorized_gate_result()

    gate["promotion_plan"][
        "candidate_parameters"
    ] = {
        "score_threshold": 70,
    }

    with pytest.raises(
        PromotionRequestError
    ):
        _evaluate(
            monkeypatch,
            gate,
        )


def test_authorized_gate_must_require_manual_execution(
    monkeypatch,
):
    gate = _authorized_gate_result()

    gate["promotion_plan"][
        "requires_manual_execution"
    ] = False

    with pytest.raises(
        PromotionRequestError
    ):
        _evaluate(
            monkeypatch,
            gate,
        )


def test_authorized_gate_cannot_enable_automatic_execution(
    monkeypatch,
):
    gate = _authorized_gate_result()

    gate["promotion_plan"][
        "automatic_execution"
    ] = True

    with pytest.raises(
        PromotionRequestError
    ):
        _evaluate(
            monkeypatch,
            gate,
        )


@pytest.mark.parametrize(
    "unsafe_field",
    [
        "automatic_promotion_allowed",
        "experiment_can_mutate_champion",
        "real_money_execution_allowed",
    ],
)
def test_unsafe_gate_permission_fails_closed(
    monkeypatch,
    unsafe_field,
):
    gate = _authorized_gate_result()

    gate[unsafe_field] = True

    with pytest.raises(
        PromotionRequestError
    ):
        _evaluate(
            monkeypatch,
            gate,
        )


def test_request_id_is_deterministic(
    monkeypatch,
):
    first, _, _, _, _ = _evaluate(
        monkeypatch,
        _authorized_gate_result(),
    )

    second, _, _, _, _ = _evaluate(
        monkeypatch,
        _authorized_gate_result(),
    )

    first_request = first[
        "promotion_request"
    ]

    second_request = second[
        "promotion_request"
    ]

    assert (
        first_request["request_id"]
        == second_request["request_id"]
    )


def test_request_has_integrity_fingerprints(
    monkeypatch,
):
    result, _, _, _, _ = _evaluate(
        monkeypatch,
        _authorized_gate_result(),
    )

    request = result[
        "promotion_request"
    ]

    assert len(
        request[
            "from_parameters_fingerprint"
        ]
    ) == 64

    assert len(
        request[
            "candidate_parameters_fingerprint"
        ]
    ) == 64

    assert (
        request[
            "from_parameters_fingerprint"
        ]
        != request[
            "candidate_parameters_fingerprint"
        ]
    )


def test_request_never_executes_or_mutates(
    monkeypatch,
):
    result, _, _, _, _ = _evaluate(
        monkeypatch,
        _authorized_gate_result(),
    )

    request = result[
        "promotion_request"
    ]

    assert (
        request[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )

    assert (
        request[
            "unattended_promotion_allowed"
        ]
        is False
    )

    assert (
        request[
            "real_money_execution_allowed"
        ]
        is False
    )

    assert (
        request[
            "automatic_rollback_allowed"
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

    assert (
        request["rollback_executed"]
        is False
    )


def test_inputs_are_not_mutated(
    monkeypatch,
):
    gate = _authorized_gate_result()

    config = _champion_config()

    gate_before = deepcopy(gate)
    config_before = deepcopy(config)

    (
        _,
        _,
        experiment_result,
        proposal,
        _,
    ) = _evaluate(
        monkeypatch,
        gate,
        champion_config=config,
    )

    assert gate == gate_before
    assert config == config_before

    assert experiment_result == {
        "source": "experiment"
    }

    assert proposal == {
        "source": "proposal"
    }


def test_invalid_champion_config_fails_closed(
    monkeypatch,
):
    config = _champion_config()

    config["parameters"][
        "score_threshold"
    ] = 70

    with pytest.raises(
        PromotionRequestError
    ):
        _evaluate(
            monkeypatch,
            _authorized_gate_result(),
            champion_config=config,
        )


def test_wrong_gate_version_fails_closed(
    monkeypatch,
):
    gate = _authorized_gate_result()

    gate["gate_version"] = (
        "unexpected_gate_version"
    )

    with pytest.raises(
        PromotionRequestError
    ):
        _evaluate(
            monkeypatch,
            gate,
        )
