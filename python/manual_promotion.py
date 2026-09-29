"""Protected manual promotion gate for Phase 4.

This module validates whether an accepted Challenger is eligible
to be handed to a separate manual promotion action.

It never mutates the Champion, never promotes automatically,
and never performs real-money execution.
"""

from typing import Any

from python.experiment_contract import (
    AUTOMATIC_PROMOTION_ALLOWED,
    DECISION_ACCEPTED,
    EXPERIMENT_CAN_MUTATE_CHAMPION,
    PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION,
    PROMOTION_STATUS_PENDING_MANUAL,
    REAL_MONEY_EXECUTION_ALLOWED,
    TEST_STATUS_DECIDED,
)


MANUAL_PROMOTION_GATE_VERSION = (
    "manual_promotion_gate_v1"
)


def _nonempty_string(
    value: Any,
) -> bool:
    return (
        isinstance(value, str)
        and bool(value.strip())
    )


def evaluate_manual_promotion_gate(
    *,
    experiment_result: dict[str, Any],
    proposal: dict[str, Any],
    current_champion_version: str,
    requested_test_id: str,
    requested_proposal_id: str,
    manual_approval: bool,
) -> dict[str, Any]:
    """Validate an explicit manual promotion request."""

    result: dict[str, Any] = {
        "gate_version": (
            MANUAL_PROMOTION_GATE_VERSION
        ),
        "authorized_for_manual_promotion": False,
        "manual_approval_required": True,
        "manual_approval_received": (
            manual_approval is True
        ),
        "automatic_promotion_allowed": (
            AUTOMATIC_PROMOTION_ALLOWED
        ),
        "experiment_can_mutate_champion": (
            EXPERIMENT_CAN_MUTATE_CHAMPION
        ),
        "real_money_execution_allowed": (
            REAL_MONEY_EXECUTION_ALLOWED
        ),
        "reasons": [],
        "promotion_plan": None,
    }

    reasons: list[str] = []

    if not isinstance(
        experiment_result,
        dict,
    ):
        reasons.append(
            "invalid_experiment_result"
        )

    if not isinstance(
        proposal,
        dict,
    ):
        reasons.append(
            "invalid_proposal"
        )

    if reasons:
        result["reasons"] = reasons
        return result

    # -----------------------------------------
    # Explicit human approval is mandatory.
    # -----------------------------------------

    if manual_approval is not True:
        reasons.append(
            "manual_approval_required"
        )

    # -----------------------------------------
    # Experiment must be fully decided and
    # explicitly accepted.
    # -----------------------------------------

    if (
        experiment_result.get("status")
        != TEST_STATUS_DECIDED
    ):
        reasons.append(
            "experiment_not_decided"
        )

    if (
        experiment_result.get("decision")
        != DECISION_ACCEPTED
    ):
        reasons.append(
            "experiment_not_accepted"
        )

    if (
        experiment_result.get(
            "promotion_status"
        )
        != PROMOTION_STATUS_PENDING_MANUAL
    ):
        reasons.append(
            "promotion_not_pending_manual"
        )

    # -----------------------------------------
    # Safety flags must remain explicitly false.
    # Missing values fail closed.
    # -----------------------------------------

    if (
        experiment_result.get(
            "automatic_promotion_allowed"
        )
        is not False
    ):
        reasons.append(
            "unsafe_experiment_promotion_flag"
        )

    if (
        proposal.get(
            "automatic_promotion_allowed"
        )
        is not False
    ):
        reasons.append(
            "unsafe_proposal_promotion_flag"
        )

    # -----------------------------------------
    # Proposal must also be waiting for manual
    # promotion.
    # -----------------------------------------

    if (
        proposal.get("status")
        !=
        PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION
    ):
        reasons.append(
            "proposal_not_pending_manual_promotion"
        )

    # -----------------------------------------
    # Exact experiment/proposal identity checks.
    # -----------------------------------------

    result_test_id = (
        experiment_result.get("test_id")
    )

    result_proposal_id = (
        experiment_result.get(
            "proposal_id"
        )
    )

    proposal_id = proposal.get(
        "proposal_id"
    )

    if (
        not _nonempty_string(
            requested_test_id
        )
        or requested_test_id
        != result_test_id
    ):
        reasons.append(
            "test_id_mismatch"
        )

    if (
        not _nonempty_string(
            requested_proposal_id
        )
        or requested_proposal_id
        != result_proposal_id
        or requested_proposal_id
        != proposal_id
    ):
        reasons.append(
            "proposal_id_mismatch"
        )

    # -----------------------------------------
    # The Champion must still be the exact
    # Champion against which this Challenger
    # was tested.
    # -----------------------------------------

    result_champion_version = (
        experiment_result.get(
            "champion_version"
        )
    )

    proposal_champion_version = (
        proposal.get(
            "champion_version"
        )
    )

    if (
        not _nonempty_string(
            current_champion_version
        )
        or current_champion_version
        != result_champion_version
        or current_champion_version
        != proposal_champion_version
    ):
        reasons.append(
            "champion_version_mismatch"
        )

    # -----------------------------------------
    # Candidate identity must also match.
    # -----------------------------------------

    challenger_version = (
        experiment_result.get(
            "challenger_version"
        )
    )

    proposed_challenger_version = (
        proposal.get(
            "proposed_challenger_version"
        )
    )

    if (
        not _nonempty_string(
            challenger_version
        )
        or challenger_version
        != proposed_challenger_version
    ):
        reasons.append(
            "challenger_version_mismatch"
        )

    # -----------------------------------------
    # Verify the tested Champion parameters
    # match the proposal baseline.
    # -----------------------------------------

    champion_parameters = (
        experiment_result.get(
            "champion_parameters"
        )
    )

    proposal_current_parameters = (
        proposal.get(
            "current_parameters"
        )
    )

    if (
        not isinstance(
            champion_parameters,
            dict,
        )
        or not isinstance(
            proposal_current_parameters,
            dict,
        )
        or champion_parameters
        != proposal_current_parameters
    ):
        reasons.append(
            "champion_parameters_mismatch"
        )

    # -----------------------------------------
    # Verify the candidate parameters.
    # -----------------------------------------

    challenger_parameters = (
        experiment_result.get(
            "challenger_parameters"
        )
    )

    proposed_parameters = (
        proposal.get(
            "proposed_parameters"
        )
    )

    if (
        not isinstance(
            challenger_parameters,
            dict,
        )
        or not challenger_parameters
    ):
        reasons.append(
            "invalid_challenger_parameters"
        )

    if (
        not isinstance(
            proposed_parameters,
            dict,
        )
        or not proposed_parameters
    ):
        reasons.append(
            "invalid_proposed_parameters"
        )

    elif isinstance(
        challenger_parameters,
        dict,
    ):
        for (
            parameter_name,
            parameter_value,
        ) in proposed_parameters.items():

            if (
                challenger_parameters.get(
                    parameter_name
                )
                != parameter_value
            ):
                reasons.append(
                    "candidate_parameters_do_not_"
                    "match_proposal"
                )
                break

    result["reasons"] = reasons

    # -----------------------------------------
    # Any problem fails closed.
    # -----------------------------------------

    if reasons:
        return result

    # -----------------------------------------
    # Gate passed.
    #
    # This is ONLY authorization for a later
    # explicit manual action.
    #
    # Nothing is mutated here.
    # -----------------------------------------

    result[
        "authorized_for_manual_promotion"
    ] = True

    result["promotion_plan"] = {
        "test_id": requested_test_id,
        "proposal_id": (
            requested_proposal_id
        ),
        "from_champion_version": (
            current_champion_version
        ),
        "candidate_version": (
            challenger_version
        ),
        "candidate_parameters": dict(
            challenger_parameters
        ),
        "requires_manual_execution": True,
        "automatic_execution": False,
    }

    return result
