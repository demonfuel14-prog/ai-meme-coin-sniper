"""Phase 5 accepted-experiment promotion revalidation.

This module revalidates a Phase 4 accepted Challenger experiment before
a protected Champion-promotion transaction may proceed.

It does not mutate the Champion, persist a promotion, execute trades,
perform rollback, or replace the stale-Champion protection added later.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from python.challenger_testing import (
    compare_final_test_performance,
)
from python.experiment_contract import (
    DECISION_ACCEPTED,
    PROMOTION_STATUS_PENDING_MANUAL,
    PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION,
    TEST_STATUS_DECIDED,
)
from python.experiment_decision import (
    evaluate_final_experiment_decision,
)
from python.experiment_evidence_requirements import (
    assess_experiment_evidence_requirements,
)
from python.experiment_rejection_rules import (
    evaluate_experiment_rejection_rules,
)
from python.promotion_request import (
    PROMOTION_REQUEST_STATUS_AUTHORIZED,
    PROMOTION_REQUEST_STATUS_BLOCKED,
    evaluate_promotion_request,
)


PROMOTION_REVALIDATION_VERSION = (
    "promotion_revalidation_v1"
)

REVALIDATION_STATUS_READY = "REVALIDATED"
REVALIDATION_STATUS_BLOCKED = "BLOCKED"


def _append_reason(
    reasons: list[str],
    reason: str,
) -> None:
    if reason not in reasons:
        reasons.append(reason)


def _nonempty_string(value: Any) -> bool:
    return (
        isinstance(value, str)
        and bool(value.strip())
        and value == value.strip()
    )


def _drain_is_complete(
    draining: dict[str, Any],
) -> bool:
    completed_at = draining.get(
        "completed_at"
    )

    try:
        champion_open = int(
            draining.get(
                "champion_open_positions",
                -1,
            )
        )
        challenger_open = int(
            draining.get(
                "challenger_open_positions",
                -1,
            )
        )
    except (TypeError, ValueError):
        return False

    return (
        _nonempty_string(completed_at)
        and champion_open == 0
        and challenger_open == 0
    )


def revalidate_accepted_experiment(
    *,
    experiment_result: dict[str, Any],
    proposal: dict[str, Any],
    promotion_request: dict[str, Any],
) -> dict[str, Any]:
    """Revalidate an accepted experiment from its protected evidence.

    This function deliberately does not compare against the *current*
    canonical Champion. Stale-Champion protection is a separate Phase 5
    boundary and is added in Step 6.
    """

    reasons: list[str] = []

    if not isinstance(
        experiment_result,
        dict,
    ):
        return {
            "revalidation_version": (
                PROMOTION_REVALIDATION_VERSION
            ),
            "ready": False,
            "status": (
                REVALIDATION_STATUS_BLOCKED
            ),
            "reasons": [
                "invalid_experiment_result"
            ],
            "recomputed_evidence_requirements": None,
            "recomputed_comparison": None,
            "recomputed_rejection_rules": None,
            "recomputed_final_decision": None,
            "champion_mutation_performed": False,
            "transaction_executed": False,
        }

    if not isinstance(proposal, dict):
        _append_reason(
            reasons,
            "invalid_proposal",
        )

    if not isinstance(
        promotion_request,
        dict,
    ):
        _append_reason(
            reasons,
            "invalid_promotion_request",
        )

    if reasons:
        return {
            "revalidation_version": (
                PROMOTION_REVALIDATION_VERSION
            ),
            "ready": False,
            "status": (
                REVALIDATION_STATUS_BLOCKED
            ),
            "reasons": reasons,
            "recomputed_evidence_requirements": None,
            "recomputed_comparison": None,
            "recomputed_rejection_rules": None,
            "recomputed_final_decision": None,
            "champion_mutation_performed": False,
            "transaction_executed": False,
        }

    # ------------------------------------------------------------
    # Stored Phase 4 terminal state
    # ------------------------------------------------------------

    if (
        experiment_result.get("status")
        != TEST_STATUS_DECIDED
    ):
        _append_reason(
            reasons,
            "experiment_not_decided",
        )

    if (
        experiment_result.get("decision")
        != DECISION_ACCEPTED
    ):
        _append_reason(
            reasons,
            "experiment_not_accepted",
        )

    if (
        experiment_result.get(
            "promotion_status"
        )
        != PROMOTION_STATUS_PENDING_MANUAL
    ):
        _append_reason(
            reasons,
            "promotion_not_pending_manual",
        )

    if (
        experiment_result.get(
            "automatic_promotion_allowed"
        )
        is not False
    ):
        _append_reason(
            reasons,
            "unsafe_experiment_promotion_flag",
        )

    if (
        experiment_result.get(
            "fair_comparison"
        )
        is not True
    ):
        _append_reason(
            reasons,
            "fair_comparison_not_verified",
        )

    # ------------------------------------------------------------
    # Proposal state
    # ------------------------------------------------------------

    if (
        proposal.get("status")
        != PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION
    ):
        _append_reason(
            reasons,
            "proposal_not_pending_promotion",
        )

    if (
        proposal.get("decision")
        != DECISION_ACCEPTED
    ):
        _append_reason(
            reasons,
            "proposal_not_accepted",
        )

    if (
        proposal.get(
            "automatic_promotion_allowed"
        )
        is not False
    ):
        _append_reason(
            reasons,
            "unsafe_proposal_promotion_flag",
        )

    # ------------------------------------------------------------
    # Promotion request safety
    # ------------------------------------------------------------

    if (
        promotion_request.get("status")
        != PROMOTION_REQUEST_STATUS_AUTHORIZED
    ):
        _append_reason(
            reasons,
            "promotion_request_not_authorized",
        )

    if (
        promotion_request.get(
            "manual_approval_received"
        )
        is not True
    ):
        _append_reason(
            reasons,
            "manual_approval_not_verified",
        )

    if (
        promotion_request.get(
            "requires_manual_execution"
        )
        is not True
    ):
        _append_reason(
            reasons,
            "manual_execution_not_required",
        )

    if (
        promotion_request.get(
            "automatic_execution"
        )
        is not False
    ):
        _append_reason(
            reasons,
            "automatic_execution_enabled",
        )

    unsafe_false_fields = (
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
        "champion_mutation_performed",
        "transaction_executed",
        "rollback_executed",
    )

    for field in unsafe_false_fields:
        if (
            promotion_request.get(field)
            is not False
        ):
            _append_reason(
                reasons,
                f"unsafe_request_field:{field}",
            )

    # ------------------------------------------------------------
    # Cross-layer identity binding
    # ------------------------------------------------------------

    result_test_id = (
        experiment_result.get("test_id")
    )
    result_proposal_id = (
        experiment_result.get("proposal_id")
    )
    result_champion_version = (
        experiment_result.get(
            "champion_version"
        )
    )
    result_challenger_version = (
        experiment_result.get(
            "challenger_version"
        )
    )

    if not _nonempty_string(
        result_test_id
    ):
        _append_reason(
            reasons,
            "invalid_experiment_test_id",
        )

    if not _nonempty_string(
        result_proposal_id
    ):
        _append_reason(
            reasons,
            "invalid_experiment_proposal_id",
        )

    if not _nonempty_string(
        result_champion_version
    ):
        _append_reason(
            reasons,
            "invalid_experiment_champion_version",
        )

    if not _nonempty_string(
        result_challenger_version
    ):
        _append_reason(
            reasons,
            "invalid_experiment_challenger_version",
        )

    if (
        promotion_request.get("test_id")
        != result_test_id
    ):
        _append_reason(
            reasons,
            "test_id_mismatch",
        )

    if (
        proposal.get("proposal_id")
        != result_proposal_id
        or promotion_request.get(
            "proposal_id"
        )
        != result_proposal_id
    ):
        _append_reason(
            reasons,
            "proposal_id_mismatch",
        )

    if (
        proposal.get("champion_version")
        != result_champion_version
        or promotion_request.get(
            "from_champion_version"
        )
        != result_champion_version
    ):
        _append_reason(
            reasons,
            "experiment_champion_identity_mismatch",
        )

    if (
        proposal.get(
            "proposed_challenger_version"
        )
        != result_challenger_version
        or promotion_request.get(
            "candidate_version"
        )
        != result_challenger_version
    ):
        _append_reason(
            reasons,
            "challenger_identity_mismatch",
        )

    # ------------------------------------------------------------
    # Parameter binding
    # ------------------------------------------------------------

    champion_parameters = (
        experiment_result.get(
            "champion_parameters"
        )
    )
    challenger_parameters = (
        experiment_result.get(
            "challenger_parameters"
        )
    )

    if not isinstance(
        champion_parameters,
        dict,
    ):
        _append_reason(
            reasons,
            "invalid_experiment_champion_parameters",
        )

    if not isinstance(
        challenger_parameters,
        dict,
    ):
        _append_reason(
            reasons,
            "invalid_experiment_challenger_parameters",
        )

    if isinstance(
        champion_parameters,
        dict,
    ):
        if (
            promotion_request.get(
                "from_parameters"
            )
            != champion_parameters
        ):
            _append_reason(
                reasons,
                "champion_parameter_mismatch",
            )

    if isinstance(
        challenger_parameters,
        dict,
    ):
        if (
            promotion_request.get(
                "candidate_parameters"
            )
            != challenger_parameters
        ):
            _append_reason(
                reasons,
                "candidate_parameter_mismatch",
            )

        proposed_changes = (
            proposal.get(
                "proposed_parameters"
            )
        )

        if not isinstance(
            proposed_changes,
            dict,
        ):
            _append_reason(
                reasons,
                "invalid_proposed_parameters",
            )
        else:
            for key, value in (
                proposed_changes.items()
            ):
                if (
                    challenger_parameters.get(
                        key
                    )
                    != value
                ):
                    _append_reason(
                        reasons,
                        "proposal_candidate_parameter_mismatch",
                    )
                    break

    # ------------------------------------------------------------
    # Recompute minimum evidence from stored raw summaries
    # ------------------------------------------------------------

    observation_sample = (
        experiment_result.get(
            "observation_sample"
        )
    )
    draining = experiment_result.get(
        "draining"
    )
    champion_summary = (
        experiment_result.get(
            "test_champion_summary"
        )
    )
    challenger_summary = (
        experiment_result.get(
            "challenger_summary"
        )
    )

    if not isinstance(
        observation_sample,
        dict,
    ):
        _append_reason(
            reasons,
            "missing_observation_sample",
        )

    if not isinstance(
        draining,
        dict,
    ):
        _append_reason(
            reasons,
            "missing_draining_state",
        )

    if not isinstance(
        champion_summary,
        dict,
    ):
        _append_reason(
            reasons,
            "missing_champion_summary",
        )

    if not isinstance(
        challenger_summary,
        dict,
    ):
        _append_reason(
            reasons,
            "missing_challenger_summary",
        )

    stored_evidence = (
        experiment_result.get(
            "evidence_requirements"
        )
    )

    if (
        not isinstance(
            stored_evidence,
            dict,
        )
        or stored_evidence.get("ready")
        is not True
    ):
        _append_reason(
            reasons,
            "stored_evidence_not_ready",
        )

    recomputed_evidence = None
    recomputed_comparison = None
    recomputed_rejection = None
    recomputed_decision = None

    prerequisites_ready = (
        isinstance(
            observation_sample,
            dict,
        )
        and isinstance(
            draining,
            dict,
        )
        and isinstance(
            champion_summary,
            dict,
        )
        and isinstance(
            challenger_summary,
            dict,
        )
    )

    if prerequisites_ready:
        try:
            observations = int(
                observation_sample.get(
                    "observations",
                    0,
                )
            )

            sample_frozen = (
                observation_sample.get(
                    "sample_frozen"
                )
                is True
            )

            drain_complete = (
                _drain_is_complete(
                    draining
                )
            )

            recomputed_evidence = (
                assess_experiment_evidence_requirements(
                    observations=observations,
                    observation_sample_frozen=(
                        sample_frozen
                    ),
                    drain_complete=(
                        drain_complete
                    ),
                    champion_summary=(
                        champion_summary
                    ),
                    challenger_summary=(
                        challenger_summary
                    ),
                )
            )

            if (
                recomputed_evidence.get(
                    "ready"
                )
                is not True
            ):
                _append_reason(
                    reasons,
                    "recomputed_evidence_not_ready",
                )

            recomputed_comparison = (
                compare_final_test_performance(
                    champion_summary,
                    challenger_summary,
                )
            )

            recomputed_rejection = (
                evaluate_experiment_rejection_rules(
                    comparison=(
                        recomputed_comparison
                    ),
                    evidence_requirements=(
                        recomputed_evidence
                    ),
                )
            )

            recomputed_decision = (
                evaluate_final_experiment_decision(
                    comparison=(
                        recomputed_comparison
                    ),
                    evidence_requirements=(
                        recomputed_evidence
                    ),
                    rejection_rules=(
                        recomputed_rejection
                    ),
                )
            )

            if (
                recomputed_decision.get(
                    "decision_ready"
                )
                is not True
            ):
                _append_reason(
                    reasons,
                    "recomputed_decision_not_ready",
                )

            if (
                recomputed_decision.get(
                    "decision"
                )
                != DECISION_ACCEPTED
            ):
                _append_reason(
                    reasons,
                    "recomputed_decision_not_accepted",
                )

            if (
                recomputed_decision.get(
                    "automatic_promotion_allowed"
                )
                is not False
            ):
                _append_reason(
                    reasons,
                    "unsafe_recomputed_decision",
                )

        except (
            ArithmeticError,
            KeyError,
            TypeError,
            ValueError,
        ):
            _append_reason(
                reasons,
                "experiment_recomputation_failed",
            )

    ready = not reasons

    return {
        "revalidation_version": (
            PROMOTION_REVALIDATION_VERSION
        ),
        "ready": ready,
        "status": (
            REVALIDATION_STATUS_READY
            if ready
            else REVALIDATION_STATUS_BLOCKED
        ),
        "test_id": result_test_id,
        "proposal_id": result_proposal_id,
        "champion_version": (
            result_champion_version
        ),
        "challenger_version": (
            result_challenger_version
        ),
        "reasons": reasons,
        "recomputed_evidence_requirements": (
            deepcopy(
                recomputed_evidence
            )
        ),
        "recomputed_comparison": (
            deepcopy(
                recomputed_comparison
            )
        ),
        "recomputed_rejection_rules": (
            deepcopy(
                recomputed_rejection
            )
        ),
        "recomputed_final_decision": (
            deepcopy(
                recomputed_decision
            )
        ),
        "stale_champion_checked": False,
        "champion_mutation_performed": False,
        "transaction_executed": False,
    }


def evaluate_revalidated_promotion_request(
    *,
    experiment_result: dict[str, Any],
    proposal: dict[str, Any],
    champion_config: dict[str, Any],
    requested_test_id: str,
    requested_proposal_id: str,
    manual_approval: bool,
) -> dict[str, Any]:
    """Create a promotion request only if fresh revalidation succeeds."""

    initial = evaluate_promotion_request(
        experiment_result=experiment_result,
        proposal=proposal,
        champion_config=champion_config,
        requested_test_id=requested_test_id,
        requested_proposal_id=requested_proposal_id,
        manual_approval=manual_approval,
    )

    result = deepcopy(initial)

    request = result.get(
        "promotion_request"
    )

    if (
        result.get("request_ready")
        is not True
        or not isinstance(request, dict)
    ):
        result[
            "experiment_revalidation"
        ] = {
            "revalidation_version": (
                PROMOTION_REVALIDATION_VERSION
            ),
            "ready": False,
            "status": (
                REVALIDATION_STATUS_BLOCKED
            ),
            "reasons": [
                "promotion_request_not_authorized"
            ],
            "stale_champion_checked": False,
            "champion_mutation_performed": False,
            "transaction_executed": False,
        }

        return result

    revalidation = (
        revalidate_accepted_experiment(
            experiment_result=(
                experiment_result
            ),
            proposal=proposal,
            promotion_request=request,
        )
    )

    result[
        "experiment_revalidation"
    ] = revalidation

    if revalidation["ready"] is not True:
        existing_reasons = result.get(
            "reasons",
            [],
        )

        if not isinstance(
            existing_reasons,
            list,
        ):
            existing_reasons = []

        result["request_ready"] = False
        result["status"] = (
            PROMOTION_REQUEST_STATUS_BLOCKED
        )
        result["promotion_request"] = None
        result["reasons"] = (
            list(existing_reasons)
            + [
                "experiment_revalidation_failed"
            ]
            + list(
                revalidation["reasons"]
            )
        )

        return result

    protected_request = deepcopy(
        request
    )

    protected_request[
        "experiment_revalidated"
    ] = True

    protected_request[
        "experiment_revalidation_version"
    ] = PROMOTION_REVALIDATION_VERSION

    protected_request[
        "stale_champion_checked"
    ] = False

    protected_request[
        "champion_mutation_performed"
    ] = False

    protected_request[
        "transaction_executed"
    ] = False

    result["promotion_request"] = (
        protected_request
    )

    return result