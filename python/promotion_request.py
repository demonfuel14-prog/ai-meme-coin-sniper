"""Protected Phase 5 Champion promotion-request bridge.

This layer connects the Phase 4 manual-promotion authorization gate to
Phase 5 without changing the Champion.

An authorized result creates only an immutable-style transaction request.
No Champion configuration is written here.
No automatic promotion is performed here.
No real-money execution is performed here.
No rollback is performed here.
"""

from __future__ import annotations
from python.champion_versioning import ChampionVersionError, generate_next_champion_version

from copy import deepcopy
import hashlib
import json
from typing import Any

from python.champion_config_store import (
    ChampionConfigStoreError,
    build_parameter_fingerprint,
    validate_champion_config,
)
from python.champion_promotion_contract import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
    AUTOMATIC_ROLLBACK_ALLOWED,
    REAL_MONEY_EXECUTION_ALLOWED,
    UNATTENDED_PROMOTION_ALLOWED,
)
from python.manual_promotion import (
    MANUAL_PROMOTION_GATE_VERSION,
    evaluate_manual_promotion_gate,
)
from python.strategy_parameter_registry import (
    StrategyParameterValidationError,
    validate_strategy_parameters,
)


PROMOTION_REQUEST_VERSION = (
    "promotion_request_v1"
)

PROMOTION_REQUEST_STATUS_AUTHORIZED = (
    "AUTHORIZED_PENDING_TRANSACTION"
)

PROMOTION_REQUEST_STATUS_BLOCKED = (
    "BLOCKED"
)


class PromotionRequestError(RuntimeError):
    """Raised when a promotion request cannot be built safely."""


def _require_safe_contract() -> None:
    """Fail closed if any protected Phase 5 safety switch changes."""

    if AUTOMATIC_CHAMPION_PROMOTION_ALLOWED is not False:
        raise PromotionRequestError(
            "Automatic Champion promotion must remain disabled."
        )

    if UNATTENDED_PROMOTION_ALLOWED is not False:
        raise PromotionRequestError(
            "Unattended promotion must remain disabled."
        )

    if REAL_MONEY_EXECUTION_ALLOWED is not False:
        raise PromotionRequestError(
            "Real-money execution must remain disabled."
        )

    if AUTOMATIC_ROLLBACK_ALLOWED is not False:
        raise PromotionRequestError(
            "Automatic rollback must remain disabled."
        )


def _validated_candidate_parameters(
    parameters: Any,
) -> dict[str, Any]:
    try:
        validated = validate_strategy_parameters(
            parameters,
            require_all=True,
        )
    except (
        StrategyParameterValidationError,
        TypeError,
        ValueError,
    ) as error:
        raise PromotionRequestError(
            "Promotion request requires a complete "
            "valid candidate parameter set."
        ) from error

    return dict(validated)


def _validate_identifier(
    value: Any,
    name: str,
) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or value != value.strip()
    ):
        raise PromotionRequestError(
            f"{name} must be a non-empty trimmed string."
        )

    return value


def _request_id(
    *,
    test_id: str,
    proposal_id: str,
    from_champion_version: str,
    candidate_version: str,
    from_parameters_fingerprint: str,
    candidate_parameters_fingerprint: str,
) -> str:
    payload = {
        "version": PROMOTION_REQUEST_VERSION,
        "test_id": test_id,
        "proposal_id": proposal_id,
        "from_champion_version": (
            from_champion_version
        ),
        "candidate_version": candidate_version,
        "from_parameters_fingerprint": (
            from_parameters_fingerprint
        ),
        "candidate_parameters_fingerprint": (
            candidate_parameters_fingerprint
        ),
    }

    try:
        canonical = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (
        TypeError,
        ValueError,
    ) as error:
        raise PromotionRequestError(
            "Promotion request identity could "
            "not be generated safely."
        ) from error

    return (
        "promotion_request_"
        + hashlib.sha256(
            canonical
        ).hexdigest()
    )


def evaluate_promotion_request(
    *,
    experiment_result: dict[str, Any],
    proposal: dict[str, Any],
    champion_config: dict[str, Any],
    requested_test_id: str,
    requested_proposal_id: str,
    manual_approval: bool,
) -> dict[str, Any]:
    """Evaluate whether Phase 5 may create a promotion request.

    The Phase 4 manual gate remains the authorization authority.

    Even when authorization succeeds, this function only returns a
    request describing a future protected transaction. It performs no
    Champion mutation or execution.
    """

    _require_safe_contract()

    try:
        canonical_champion = (
            validate_champion_config(
                champion_config
            )
        )
    except ChampionConfigStoreError as error:
        raise PromotionRequestError(
            "Canonical Champion configuration "
            "is invalid."
        ) from error

    test_id = _validate_identifier(
        requested_test_id,
        "requested_test_id",
    )

    proposal_id = _validate_identifier(
        requested_proposal_id,
        "requested_proposal_id",
    )

    current_champion_version = (
        canonical_champion[
            "champion_version"
        ]
    )

    gate_result = (
        evaluate_manual_promotion_gate(
            experiment_result=experiment_result,
            proposal=proposal,
            current_champion_version=(
                current_champion_version
            ),
            requested_test_id=test_id,
            requested_proposal_id=proposal_id,
            manual_approval=manual_approval,
        )
    )

    if not isinstance(gate_result, dict):
        raise PromotionRequestError(
            "Manual promotion gate returned "
            "an invalid result."
        )

    if (
        gate_result.get("gate_version")
        != MANUAL_PROMOTION_GATE_VERSION
    ):
        raise PromotionRequestError(
            "Manual promotion gate version mismatch."
        )

    authorized = (
        gate_result.get(
            "authorized_for_manual_promotion"
        )
        is True
    )

    base_result = {
        "request_version": (
            PROMOTION_REQUEST_VERSION
        ),
        "request_ready": False,
        "status": (
            PROMOTION_REQUEST_STATUS_BLOCKED
        ),
        "manual_gate_version": (
            gate_result.get(
                "gate_version"
            )
        ),
        "manual_authorization_verified": False,
        "manual_approval_received": (
            gate_result.get(
                "manual_approval_received",
                False,
            )
            is True
        ),
        "automatic_champion_promotion_allowed": (
            AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        ),
        "unattended_promotion_allowed": (
            UNATTENDED_PROMOTION_ALLOWED
        ),
        "real_money_execution_allowed": (
            REAL_MONEY_EXECUTION_ALLOWED
        ),
        "automatic_rollback_allowed": (
            AUTOMATIC_ROLLBACK_ALLOWED
        ),
        "champion_mutation_performed": False,
        "transaction_executed": False,
        "rollback_executed": False,
        "reasons": deepcopy(
            gate_result.get(
                "reasons",
                [],
            )
        ),
        "promotion_request": None,
    }

    if not authorized:
        return base_result

    if (
        gate_result.get(
            "manual_approval_received"
        )
        is not True
    ):
        raise PromotionRequestError(
            "Manual gate authorized promotion "
            "without explicit manual approval."
        )

    if (
        gate_result.get(
            "automatic_promotion_allowed"
        )
        is not False
        or gate_result.get(
            "experiment_can_mutate_champion"
        )
        is not False
        or gate_result.get(
            "real_money_execution_allowed"
        )
        is not False
    ):
        raise PromotionRequestError(
            "Manual gate returned unsafe "
            "promotion permissions."
        )

    promotion_plan = gate_result.get(
        "promotion_plan"
    )

    if not isinstance(
        promotion_plan,
        dict,
    ):
        raise PromotionRequestError(
            "Authorized manual gate result "
            "is missing its promotion plan."
        )

    plan_test_id = _validate_identifier(
        promotion_plan.get("test_id"),
        "promotion_plan.test_id",
    )

    plan_proposal_id = _validate_identifier(
        promotion_plan.get("proposal_id"),
        "promotion_plan.proposal_id",
    )

    from_champion_version = (
        _validate_identifier(
            promotion_plan.get(
                "from_champion_version"
            ),
            "promotion_plan.from_champion_version",
        )
    )

    candidate_version = (
        _validate_identifier(
            promotion_plan.get(
                "candidate_version"
            ),
            "promotion_plan.candidate_version",
        )
    )
    try:
        target_champion_version = (
            generate_next_champion_version(
                from_champion_version
            )
        )
    except ChampionVersionError as exc:
        raise PromotionRequestError(
            "Current Champion version cannot produce "
            "a deterministic successor."
        ) from exc

    if plan_test_id != test_id:
        raise PromotionRequestError(
            "Manual gate test ID does not "
            "match the requested test."
        )

    if plan_proposal_id != proposal_id:
        raise PromotionRequestError(
            "Manual gate proposal ID does not "
            "match the requested proposal."
        )

    if (
        from_champion_version
        != current_champion_version
    ):
        raise PromotionRequestError(
            "Manual gate Champion version does "
            "not match the canonical Champion."
        )

    if candidate_version == from_champion_version:
        raise PromotionRequestError(
            "Candidate version must differ "
            "from the current Champion."
        )

    if (
        promotion_plan.get(
            "requires_manual_execution"
        )
        is not True
    ):
        raise PromotionRequestError(
            "Promotion plan must require "
            "manual execution."
        )

    if (
        promotion_plan.get(
            "automatic_execution"
        )
        is not False
    ):
        raise PromotionRequestError(
            "Promotion plan cannot authorize "
            "automatic execution."
        )

    candidate_parameters = (
        _validated_candidate_parameters(
            promotion_plan.get(
                "candidate_parameters"
            )
        )
    )

    from_parameters = deepcopy(
        canonical_champion[
            "parameters"
        ]
    )

    from_fingerprint = (
        canonical_champion[
            "parameters_fingerprint"
        ]
    )

    candidate_fingerprint = (
        build_parameter_fingerprint(
            candidate_parameters
        )
    )

    request_id = _request_id(
        test_id=test_id,
        proposal_id=proposal_id,
        from_champion_version=(
            from_champion_version
        ),
        candidate_version=(
            candidate_version
        ),
        from_parameters_fingerprint=(
            from_fingerprint
        ),
        candidate_parameters_fingerprint=(
            candidate_fingerprint
        ),
    )

    promotion_request = {
        "request_id": request_id,
        "request_version": (
            PROMOTION_REQUEST_VERSION
        ),
        "status": (
            PROMOTION_REQUEST_STATUS_AUTHORIZED
        ),
        "test_id": test_id,
        "proposal_id": proposal_id,
        "from_champion_version": (
            from_champion_version
        ),
        "candidate_version": (
            candidate_version
        ),
        "from_parameters": (
            from_parameters
        ),
        "candidate_parameters": deepcopy(
            candidate_parameters
        ),
        "from_parameters_fingerprint": (
            from_fingerprint
        ),
        "candidate_parameters_fingerprint": (
            candidate_fingerprint
        ),
        "manual_gate_version": (
            gate_result["gate_version"]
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
        "target_champion_version": target_champion_version,
    }

    result = dict(base_result)

    result.update(
        {
            "request_ready": True,
            "status": (
                PROMOTION_REQUEST_STATUS_AUTHORIZED
            ),
            "manual_authorization_verified": True,
            "promotion_request": (
                promotion_request
            ),
        }
    )

    return result
