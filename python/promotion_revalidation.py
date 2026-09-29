"""Final pre-transaction revalidation for Phase 5 Champion promotion.

This module verifies that the accepted experiment, proposal, canonical
Champion, and authorized promotion request still describe exactly the same
promotion.

It performs no Champion mutation, persistence, trading, promotion, or
rollback.
"""

from __future__ import annotations
from python.champion_versioning import resolve_promotion_target_version

from copy import deepcopy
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
from python.strategy_parameter_registry import (
    StrategyParameterValidationError,
    merge_strategy_parameters,
    validate_strategy_parameters,
)


PROMOTION_REVALIDATION_VERSION = (
    "promotion_revalidation_v1"
)


class PromotionRevalidationError(RuntimeError):
    """Raised when a promotion fails final pre-transaction validation."""


def _require_dict(
    value: Any,
    name: str,
) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PromotionRevalidationError(
            f"{name} must be a dictionary."
        )

    return value


def _require_identifier(
    value: Any,
    name: str,
) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or value != value.strip()
    ):
        raise PromotionRevalidationError(
            f"{name} must be a non-empty trimmed string."
        )

    return value


def _complete_parameters(
    value: Any,
    name: str,
) -> dict[str, Any]:
    try:
        validated = validate_strategy_parameters(
            value,
            require_all=True,
        )
    except (
        StrategyParameterValidationError,
        TypeError,
        ValueError,
    ) as error:
        raise PromotionRevalidationError(
            f"{name} must contain a complete "
            "valid strategy configuration."
        ) from error

    return dict(validated)


def _require_false(
    record: dict[str, Any],
    key: str,
    source: str,
) -> None:
    if record.get(key) is not False:
        raise PromotionRevalidationError(
            f"{source}.{key} must be False."
        )


def _require_optional_false(
    record: dict[str, Any],
    key: str,
    source: str,
) -> None:
    if (
        key in record
        and record.get(key) is not False
    ):
        raise PromotionRevalidationError(
            f"{source}.{key} cannot enable "
            "a protected safety capability."
        )


def _require_global_safety() -> None:
    if AUTOMATIC_CHAMPION_PROMOTION_ALLOWED is not False:
        raise PromotionRevalidationError(
            "Automatic Champion promotion must remain disabled."
        )

    if UNATTENDED_PROMOTION_ALLOWED is not False:
        raise PromotionRevalidationError(
            "Unattended promotion must remain disabled."
        )

    if REAL_MONEY_EXECUTION_ALLOWED is not False:
        raise PromotionRevalidationError(
            "Real-money execution must remain disabled."
        )

    if AUTOMATIC_ROLLBACK_ALLOWED is not False:
        raise PromotionRevalidationError(
            "Automatic rollback must remain disabled."
        )


def revalidate_promotion_request(
    *,
    experiment_result: dict[str, Any],
    proposal: dict[str, Any],
    champion_config: dict[str, Any],
    promotion_request: dict[str, Any],
) -> dict[str, Any]:
    """Revalidate every protected fact immediately before a transaction.

    Success means only that a later protected transaction may be prepared.
    It does not authorize automatic execution and does not change Champion.
    """

    _require_global_safety()

    experiment = _require_dict(
        experiment_result,
        "experiment_result",
    )

    proposal_record = _require_dict(
        proposal,
        "proposal",
    )

    request = _require_dict(
        promotion_request,
        "promotion_request",
    )

    try:
        canonical_champion = (
            validate_champion_config(
                champion_config
            )
        )
    except ChampionConfigStoreError as error:
        raise PromotionRevalidationError(
            "Canonical Champion configuration is invalid."
        ) from error

    # ------------------------------------------------------------
    # Validate authorized Phase 5 request
    # ------------------------------------------------------------

    if (
        request.get("request_version")
        != PROMOTION_REQUEST_VERSION
    ):
        raise PromotionRevalidationError(
            "Promotion request version mismatch."
        )

    if (
        request.get("status")
        != PROMOTION_REQUEST_STATUS_AUTHORIZED
    ):
        raise PromotionRevalidationError(
            "Promotion request is not authorized "
            "for transaction preparation."
        )

    request_id = _require_identifier(
        request.get("request_id"),
        "promotion_request.request_id",
    )

    test_id = _require_identifier(
        request.get("test_id"),
        "promotion_request.test_id",
    )

    proposal_id = _require_identifier(
        request.get("proposal_id"),
        "promotion_request.proposal_id",
    )

    from_champion_version = _require_identifier(
        request.get("from_champion_version"),
        "promotion_request.from_champion_version",
    )

    candidate_version = _require_identifier(
        request.get("candidate_version"),
        "promotion_request.candidate_version",
    )
    target_champion_version = (
        resolve_promotion_target_version(
            request
        )
    )

    if target_champion_version is None:
        raise PromotionRevalidationError(
            "Promotion target Champion version is invalid."
        )

    if candidate_version == from_champion_version:
        raise PromotionRevalidationError(
            "Candidate version must differ from Champion."
        )

    if (
        request.get("manual_gate_version")
        != MANUAL_PROMOTION_GATE_VERSION
    ):
        raise PromotionRevalidationError(
            "Manual promotion gate version mismatch."
        )

    if (
        request.get("manual_approval_received")
        is not True
    ):
        raise PromotionRevalidationError(
            "Explicit manual approval is required."
        )

    if (
        request.get("requires_manual_execution")
        is not True
    ):
        raise PromotionRevalidationError(
            "Promotion must require manual execution."
        )

    if (
        request.get("automatic_execution")
        is not False
    ):
        raise PromotionRevalidationError(
            "Automatic promotion execution is prohibited."
        )

    for key in (
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
        "champion_mutation_performed",
        "transaction_executed",
        "rollback_executed",
    ):
        _require_false(
            request,
            key,
            "promotion_request",
        )

    # ------------------------------------------------------------
    # Revalidate canonical current Champion
    # ------------------------------------------------------------

    canonical_version = (
        canonical_champion[
            "champion_version"
        ]
    )

    canonical_parameters = deepcopy(
        canonical_champion[
            "parameters"
        ]
    )

    canonical_fingerprint = (
        canonical_champion[
            "parameters_fingerprint"
        ]
    )

    if (
        from_champion_version
        != canonical_version
    ):
        raise PromotionRevalidationError(
            "Promotion request Champion version "
            "does not match the canonical Champion."
        )

    request_from_parameters = (
        _complete_parameters(
            request.get("from_parameters"),
            "promotion_request.from_parameters",
        )
    )

    if (
        request_from_parameters
        != canonical_parameters
    ):
        raise PromotionRevalidationError(
            "Promotion request Champion parameters "
            "do not match the canonical Champion."
        )

    if (
        request.get(
            "from_parameters_fingerprint"
        )
        != canonical_fingerprint
    ):
        raise PromotionRevalidationError(
            "Promotion request Champion fingerprint "
            "does not match the canonical Champion."
        )

    # ------------------------------------------------------------
    # Revalidate candidate snapshot + fingerprint
    # ------------------------------------------------------------

    candidate_parameters = (
        _complete_parameters(
            request.get(
                "candidate_parameters"
            ),
            "promotion_request.candidate_parameters",
        )
    )

    candidate_fingerprint = (
        build_parameter_fingerprint(
            candidate_parameters
        )
    )

    if (
        request.get(
            "candidate_parameters_fingerprint"
        )
        != candidate_fingerprint
    ):
        raise PromotionRevalidationError(
            "Candidate parameter fingerprint "
            "integrity check failed."
        )

    # ------------------------------------------------------------
    # Revalidate final accepted experiment
    # ------------------------------------------------------------

    if (
        experiment.get("status")
        != TEST_STATUS_DECIDED
    ):
        raise PromotionRevalidationError(
            "Experiment is not in DECIDED state."
        )

    if (
        experiment.get("decision")
        != DECISION_ACCEPTED
    ):
        raise PromotionRevalidationError(
            "Experiment is not ACCEPTED."
        )

    if (
        experiment.get("promotion_status")
        != PROMOTION_STATUS_PENDING_MANUAL
    ):
        raise PromotionRevalidationError(
            "Experiment is not pending manual promotion."
        )

    _require_false(
        experiment,
        "automatic_promotion_allowed",
        "experiment_result",
    )

    _require_optional_false(
        experiment,
        "experiment_can_mutate_champion",
        "experiment_result",
    )

    _require_optional_false(
        experiment,
        "real_money_execution_allowed",
        "experiment_result",
    )

    if experiment.get("test_id") != test_id:
        raise PromotionRevalidationError(
            "Experiment test ID does not match request."
        )

    if (
        experiment.get("proposal_id")
        != proposal_id
    ):
        raise PromotionRevalidationError(
            "Experiment proposal ID does not match request."
        )

    if (
        experiment.get("champion_version")
        != canonical_version
    ):
        raise PromotionRevalidationError(
            "Experiment Champion version does "
            "not match canonical Champion."
        )

    if (
        experiment.get("challenger_version")
        != candidate_version
    ):
        raise PromotionRevalidationError(
            "Experiment Challenger version does "
            "not match promotion candidate."
        )

    experiment_champion_parameters = (
        _complete_parameters(
            experiment.get(
                "champion_parameters"
            ),
            "experiment_result.champion_parameters",
        )
    )

    if (
        experiment_champion_parameters
        != canonical_parameters
    ):
        raise PromotionRevalidationError(
            "Experiment Champion parameters "
            "do not match canonical Champion."
        )

    experiment_candidate_parameters = (
        _complete_parameters(
            experiment.get(
                "challenger_parameters"
            ),
            "experiment_result.challenger_parameters",
        )
    )

    if (
        experiment_candidate_parameters
        != candidate_parameters
    ):
        raise PromotionRevalidationError(
            "Experiment Challenger parameters "
            "do not match promotion request."
        )

    # ------------------------------------------------------------
    # Revalidate accepted proposal
    # ------------------------------------------------------------

    if (
        proposal_record.get("status")
        != PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION
    ):
        raise PromotionRevalidationError(
            "Proposal is not accepted pending promotion."
        )

    _require_false(
        proposal_record,
        "automatic_promotion_allowed",
        "proposal",
    )

    if (
        proposal_record.get("proposal_id")
        != proposal_id
    ):
        raise PromotionRevalidationError(
            "Proposal ID does not match request."
        )

    if (
        proposal_record.get("test_id")
        != test_id
    ):
        raise PromotionRevalidationError(
            "Proposal test ID does not match request."
        )

    if (
        proposal_record.get("champion_version")
        != canonical_version
    ):
        raise PromotionRevalidationError(
            "Proposal Champion version does "
            "not match canonical Champion."
        )

    if (
        proposal_record.get(
            "proposed_challenger_version"
        )
        != candidate_version
    ):
        raise PromotionRevalidationError(
            "Proposal Challenger version does "
            "not match promotion candidate."
        )

    current_parameters = (
        proposal_record.get(
            "current_parameters"
        )
    )

    if not isinstance(
        current_parameters,
        dict,
    ):
        raise PromotionRevalidationError(
            "Proposal current parameters are invalid."
        )

    try:
        reconstructed_current = (
            merge_strategy_parameters(
                canonical_parameters,
                current_parameters,
            )
        )
    except (
        StrategyParameterValidationError,
        TypeError,
        ValueError,
    ) as error:
        raise PromotionRevalidationError(
            "Proposal current parameters "
            "could not be validated."
        ) from error

    if (
        dict(reconstructed_current)
        != canonical_parameters
    ):
        raise PromotionRevalidationError(
            "Proposal was generated against "
            "different Champion parameters."
        )

    proposed_parameters = (
        proposal_record.get(
            "proposed_parameters"
        )
    )

    if not isinstance(
        proposed_parameters,
        dict,
    ):
        raise PromotionRevalidationError(
            "Proposal candidate parameters are invalid."
        )

    try:
        reconstructed_candidate = (
            merge_strategy_parameters(
                canonical_parameters,
                proposed_parameters,
            )
        )
    except (
        StrategyParameterValidationError,
        TypeError,
        ValueError,
    ) as error:
        raise PromotionRevalidationError(
            "Proposal candidate parameters "
            "could not be reconstructed."
        ) from error

    if (
        dict(reconstructed_candidate)
        != candidate_parameters
    ):
        raise PromotionRevalidationError(
            "Proposal candidate parameters "
            "do not match promotion request."
        )

    return {
        "revalidation_version": (
            PROMOTION_REVALIDATION_VERSION
        ),
        "ready_for_promotion_transaction": True,
        "request_id": request_id,
        "test_id": test_id,
        "proposal_id": proposal_id,
        "champion_version": (
            canonical_version
        ),
        "candidate_version": (
            candidate_version
        ),
        "champion_parameters_fingerprint": (
            canonical_fingerprint
        ),
        "candidate_parameters_fingerprint": (
            candidate_fingerprint
        ),
        "experiment_accepted": True,
        "proposal_accepted": True,
        "manual_approval_verified": True,
        "champion_identity_verified": True,
        "candidate_identity_verified": True,
        "parameter_snapshots_verified": True,
        "safety_boundaries_verified": True,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "automatic_rollback_allowed": False,
        "champion_mutation_performed": False,
        "transaction_executed": False,
        "rollback_executed": False,
    }
