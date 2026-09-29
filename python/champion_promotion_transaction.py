"""Phase 5 atomic Champion promotion transaction executor.

This is the first Phase 5 component permitted to mutate the canonical
Champion configuration.

Promotion remains manually authorized. Automatic promotion, unattended
promotion, real-money execution, and automatic rollback remain disabled.
"""

from __future__ import annotations
from python.rollback_snapshot import ROLLBACK_SNAPSHOT_HISTORY_PATH, RollbackSnapshotError, append_pre_promotion_rollback_snapshot
from python.champion_versioning import resolve_promotion_target_version

from pathlib import Path
from typing import Any

from python.champion_config_store import (
    CHAMPION_CONFIG_PATH,
    ChampionConfigStoreError,
    build_champion_config,
    load_champion_config,
    replace_champion_config_atomically,
)
from python.champion_promotion_contract import (
    PROMOTION_TX_AUTHORIZED,
    PROMOTION_TX_PREPARED,
    PROMOTION_TX_COMMITTING,
    PROMOTION_TX_RECOVERY_REQUIRED,
    PROMOTION_TX_COMPLETED,
    is_valid_promotion_transition,
)
from python.promotion_revalidation import (
    PromotionRevalidationError,
    revalidate_promotion_request,
)
from python.promotion_staleness import (
    StaleChampionError,
    verify_champion_not_stale,
)
from python.promotion_audit import (
    PROMOTION_AUDIT_PATH,
    PromotionAuditError,
    append_promotion_audit_record,
)
from python.promotion_idempotency import (
    PROMOTION_IDEMPOTENCY_VERSION,
    PromotionIdempotencyError,
    evaluate_promotion_idempotency,
)


from python.proposal_staleness import (
    PROPOSAL_HISTORY_PATH,
    ProposalStalenessError,
    reconcile_stale_proposals_after_promotion,
)
from python.promotion_recovery import (
    PROMOTION_RECOVERY_PATH,
    PromotionRecoveryError,
    mark_promotion_recovery_committing,
    mark_promotion_recovery_completed,
    prepare_promotion_recovery_intent,
    recover_interrupted_promotion,
)
from python.experiment_staleness import (
    CHALLENGER_TEST_STATE_PATH,
    ExperimentStalenessError,
    reconcile_stale_active_experiment_after_promotion,
)


PROMOTION_TRANSACTION_EXECUTOR_VERSION = (
    "champion_promotion_transaction_v1"
)


class PromotionTransactionError(RuntimeError):
    """Fail-closed promotion transaction error."""

    def __init__(
        self,
        message: str,
        *,
        status: str | None = None,
    ):
        super().__init__(message)
        self.status = status


def _advance_transaction(
    states: list[str],
    next_status: str,
) -> None:
    current_status = states[-1]

    if not is_valid_promotion_transition(
        current_status,
        next_status,
    ):
        raise PromotionTransactionError(
            "Illegal promotion transaction "
            f"transition: {current_status} "
            f"-> {next_status}",
            status=current_status,
        )

    states.append(
        next_status
    )


def execute_atomic_champion_promotion(
    *,
    experiment_result: dict[str, Any],
    proposal: dict[str, Any],
    promotion_request: dict[str, Any],
    champion_path=CHAMPION_CONFIG_PATH,
    audit_path=None,
    recovery_path=None,
    proposal_history_path=None,
    challenger_test_state_path=None,
    rollback_snapshot_path=None,
) -> dict[str, Any]:
    """Execute one manually authorized atomic Champion replacement."""

    champion_path_object = Path(
        champion_path
    )

    if audit_path is None:
        champion_path_object = Path(
            champion_path
        )

        if (
            champion_path_object
            == Path(CHAMPION_CONFIG_PATH)
        ):
            audit_path = PROMOTION_AUDIT_PATH
        else:
            audit_path = (
                champion_path_object.with_name(
                    Path(
                        PROMOTION_AUDIT_PATH
                    ).name
                )
            )

    if recovery_path is None:
        champion_path_object = Path(
            champion_path
        )

        if (
            champion_path_object
            == Path(CHAMPION_CONFIG_PATH)
        ):
            recovery_path = PROMOTION_RECOVERY_PATH
        else:
            recovery_path = (
                champion_path_object.with_name(
                    Path(
                        PROMOTION_RECOVERY_PATH
                    ).name
                )
            )

    if proposal_history_path is None:
        champion_path_object = Path(
            champion_path
        )

        if (
            champion_path_object
            == Path(CHAMPION_CONFIG_PATH)
        ):
            proposal_history_path = (
                PROPOSAL_HISTORY_PATH
            )
        else:
            proposal_history_path = (
                champion_path_object.with_name(
                    Path(
                        PROPOSAL_HISTORY_PATH
                    ).name
                )
            )

    if challenger_test_state_path is None:
        champion_path_object = Path(
            champion_path
        )

        if (
            champion_path_object
            == Path(CHAMPION_CONFIG_PATH)
        ):
            challenger_test_state_path = (
                CHALLENGER_TEST_STATE_PATH
            )
        else:
            challenger_test_state_path = (
                champion_path_object.with_name(
                    Path(
                        CHALLENGER_TEST_STATE_PATH
                    ).name
                )
            )
    if rollback_snapshot_path is None:
        if (
            champion_path_object
            == Path(CHAMPION_CONFIG_PATH)
        ):
            rollback_snapshot_path = (
                ROLLBACK_SNAPSHOT_HISTORY_PATH
            )
        else:
            rollback_snapshot_path = (
                champion_path_object.with_name(
                    Path(
                        ROLLBACK_SNAPSHOT_HISTORY_PATH
                    ).name
                )
            )

    current_champion = load_champion_config(
        champion_path
    )

    if current_champion is None:
        raise PromotionTransactionError(
            "Canonical Champion is missing.",
            status=PROMOTION_TX_AUTHORIZED,
        )

    try:
        recovery = recover_interrupted_promotion(
            current_champion=current_champion,
            promotion_request=promotion_request,
            audit_path=audit_path,
            recovery_path=recovery_path,
        )

    except PromotionRecoveryError as exc:
        raise PromotionTransactionError(
            "Promotion restart recovery failed.",
            status=PROMOTION_TX_RECOVERY_REQUIRED,
        ) from exc

    try:
        idempotency = evaluate_promotion_idempotency(
            current_champion=current_champion,
            promotion_request=promotion_request,
            audit_path=audit_path,
        )

    except PromotionIdempotencyError as exc:
        raise PromotionTransactionError(
            "Promotion idempotency validation failed.",
            status=PROMOTION_TX_RECOVERY_REQUIRED,
        ) from exc

    if idempotency["idempotent_replay"]:
        try:
            proposal_reconciliation = (
                reconcile_stale_proposals_after_promotion(
                    current_champion=current_champion,
                    promoted_proposal_id=(
                        promotion_request[
                            "proposal_id"
                        ]
                    ),
                    path=proposal_history_path,
                )
            )

        except ProposalStalenessError as exc:
            raise PromotionTransactionError(
                "Completed promotion replay could not "
                "reconcile stale proposals.",
                status=PROMOTION_TX_RECOVERY_REQUIRED,
            ) from exc

        try:
            experiment_reconciliation = (
                reconcile_stale_active_experiment_after_promotion(
                    current_champion=current_champion,
                    promoted_proposal_id=(
                        promotion_request[
                            "proposal_id"
                        ]
                    ),
                    challenger_test_state_path=(
                        challenger_test_state_path
                    ),
                    proposal_history_path=(
                        proposal_history_path
                    ),
                )
            )
        except ExperimentStalenessError as exc:
            raise PromotionTransactionError(
                "Completed promotion replay could "
                "not reconcile stale Challenger "
                "experiment.",
                status=PROMOTION_TX_RECOVERY_REQUIRED,
            ) from exc
        return {
            "transaction_executor_version": (
                PROMOTION_TRANSACTION_EXECUTOR_VERSION
            ),
            "status": PROMOTION_TX_COMPLETED,
            "state_transitions": [
                PROMOTION_TX_COMPLETED
            ],
            "request_id": promotion_request[
                "request_id"
            ],
            "test_id": promotion_request[
                "test_id"
            ],
            "proposal_id": promotion_request[
                "proposal_id"
            ],
            "previous_champion": idempotency[
                "previous_champion"
            ],
            "new_champion": current_champion,
            "revalidation_passed": True,
            "revalidation_reused_from_audit": True,
            "stale_champion_check_passed": True,
            "stale_check_replaced_by_idempotency_proof": True,
            "idempotency_version": (
                PROMOTION_IDEMPOTENCY_VERSION
            ),
            "idempotent_replay": True,
            "champion_mutation_performed": False,
            "transaction_executed": False,
            "audit_recorded": True,
            "audit_record_appended": False,
            "audit_record": idempotency[
                "audit_record"
            ],
            "rollback_executed": False,
            "automatic_champion_promotion_allowed": False,
            "unattended_promotion_allowed": False,
            "real_money_execution_allowed": False,
            "automatic_rollback_allowed": False,
        }

    try:
        revalidation = (
            revalidate_promotion_request(
                experiment_result=(
                    experiment_result
                ),
                proposal=proposal,
                champion_config=(
                    current_champion
                ),
                promotion_request=(
                    promotion_request
                ),
            )
        )
    except PromotionRevalidationError as exc:
        raise PromotionTransactionError(
            "Promotion revalidation failed.",
            status=PROMOTION_TX_AUTHORIZED,
        ) from exc

    if (
        revalidation.get(
            "ready_for_promotion_transaction"
        )
        is not True
    ):
        raise PromotionTransactionError(
            "Promotion request is not ready "
            "for a transaction.",
            status=PROMOTION_TX_AUTHORIZED,
        )

    try:
        staleness = (
            verify_champion_not_stale(
                experiment_result=(
                    experiment_result
                ),
                proposal=proposal,
                promotion_request=(
                    promotion_request
                ),
                champion_config=(
                    current_champion
                ),
            )
        )
    except StaleChampionError as exc:
        raise PromotionTransactionError(
            "Stale Champion protection "
            "blocked promotion.",
            status=PROMOTION_TX_AUTHORIZED,
        ) from exc

    if (
        staleness.get(
            "promotion_may_continue"
        )
        is not True
    ):
        raise PromotionTransactionError(
            "Stale Champion protection did "
            "not authorize continuation.",
            status=PROMOTION_TX_AUTHORIZED,
        )

    candidate_version = (
        promotion_request.get(
            "candidate_version"
        )
    )

    candidate_parameters = (
        promotion_request.get(
            "candidate_parameters"
        )
    )

    target_champion_version = (
        resolve_promotion_target_version(
            promotion_request
        )
    )

    if target_champion_version is None:
        raise PromotionTransactionError(
            "Promotion target Champion version is invalid.",
            status=PROMOTION_TX_AUTHORIZED,
        )

    candidate = build_champion_config(
        target_champion_version,
        candidate_parameters,
    )

    if (
        candidate["champion_version"]
        == current_champion[
            "champion_version"
        ]
    ):
        raise PromotionTransactionError(
            "Candidate Champion version must "
            "differ from current Champion.",
            status=PROMOTION_TX_AUTHORIZED,
        )


    try:
        prepare_promotion_recovery_intent(
            previous_champion=current_champion,
            new_champion=candidate,
            promotion_request=promotion_request,
            path=recovery_path,
        )

    except PromotionRecoveryError as exc:
        raise PromotionTransactionError(
            "Promotion recovery intent could "
            "not be persisted.",
            status=PROMOTION_TX_RECOVERY_REQUIRED,
        ) from exc

    states = [
        PROMOTION_TX_AUTHORIZED
    ]

    _advance_transaction(
        states,
        PROMOTION_TX_PREPARED,
    )

    try:
        rollback_snapshot = (
            append_pre_promotion_rollback_snapshot(
                previous_champion=current_champion,
                new_champion=candidate,
                promotion_request=promotion_request,
                path=rollback_snapshot_path,
            )
        )

    except RollbackSnapshotError as exc:
        raise PromotionTransactionError(
            "Pre-promotion rollback snapshot "
            "could not be persisted.",
            status=PROMOTION_TX_PREPARED,
        ) from exc

    _advance_transaction(
        states,
        PROMOTION_TX_COMMITTING,
    )

    try:
        mark_promotion_recovery_committing(
            request_id=promotion_request[
                "request_id"
            ],
            path=recovery_path,
        )

    except PromotionRecoveryError as exc:
        raise PromotionTransactionError(
            "Promotion recovery state could "
            "not enter COMMITTING.",
            status=PROMOTION_TX_RECOVERY_REQUIRED,
        ) from exc

    try:
        promoted_champion = (
            replace_champion_config_atomically(
                expected_champion_version=(
                    current_champion[
                        "champion_version"
                    ]
                ),
                expected_parameters_fingerprint=(
                    current_champion[
                        "parameters_fingerprint"
                    ]
                ),
                champion_version=(
                    candidate[
                        "champion_version"
                    ]
                ),
                parameters=(
                    candidate["parameters"]
                ),
                path=champion_path,
            )
        )
    except ChampionConfigStoreError as exc:
        if is_valid_promotion_transition(
            PROMOTION_TX_COMMITTING,
            PROMOTION_TX_RECOVERY_REQUIRED,
        ):
            failure_status = (
                PROMOTION_TX_RECOVERY_REQUIRED
            )
        else:
            failure_status = (
                PROMOTION_TX_COMMITTING
            )

        raise PromotionTransactionError(
            "Atomic Champion commit failed.",
            status=failure_status,
        ) from exc

    try:
        audit_record = append_promotion_audit_record(
            previous_champion=current_champion,
            new_champion=promoted_champion,
            promotion_request=promotion_request,
            path=audit_path,
        )
    except PromotionAuditError as exc:
        if is_valid_promotion_transition(
            PROMOTION_TX_COMMITTING,
            PROMOTION_TX_RECOVERY_REQUIRED,
        ):
            failure_status = (
                PROMOTION_TX_RECOVERY_REQUIRED
            )
        else:
            failure_status = (
                PROMOTION_TX_COMMITTING
            )

        raise PromotionTransactionError(
            "Champion committed but promotion "
            "audit persistence failed.",
            status=failure_status,
        ) from exc

    try:
        proposal_reconciliation = (
            reconcile_stale_proposals_after_promotion(
                current_champion=promoted_champion,
                promoted_proposal_id=(
                    promotion_request[
                        "proposal_id"
                    ]
                ),
                path=proposal_history_path,
            )
        )

    except ProposalStalenessError as exc:
        raise PromotionTransactionError(
            "Champion promotion completed but stale "
            "proposal reconciliation failed.",
            status=PROMOTION_TX_RECOVERY_REQUIRED,
        ) from exc

    try:
        experiment_reconciliation = (
            reconcile_stale_active_experiment_after_promotion(
                current_champion=promoted_champion,
                promoted_proposal_id=(
                    promotion_request[
                        "proposal_id"
                    ]
                ),
                challenger_test_state_path=(
                    challenger_test_state_path
                ),
                proposal_history_path=(
                    proposal_history_path
                ),
            )
        )
    except ExperimentStalenessError as exc:
        raise PromotionTransactionError(
            "Champion promotion completed but "
            "stale Challenger experiment "
            "reconciliation failed.",
            status=PROMOTION_TX_RECOVERY_REQUIRED,
        ) from exc
    try:
        mark_promotion_recovery_completed(
            request_id=promotion_request[
                "request_id"
            ],
            path=recovery_path,
        )

    except PromotionRecoveryError as exc:
        raise PromotionTransactionError(
            "Champion and audit committed but "
            "recovery completion persistence failed.",
            status=PROMOTION_TX_RECOVERY_REQUIRED,
        ) from exc

    _advance_transaction(
        states,
        PROMOTION_TX_COMPLETED,
    )

    return {
        "transaction_executor_version": (
            PROMOTION_TRANSACTION_EXECUTOR_VERSION
        ),
        "status": PROMOTION_TX_COMPLETED,
        "state_transitions": states,
        "request_id": (
            promotion_request.get(
                "request_id"
            )
        ),
        "test_id": (
            promotion_request.get(
                "test_id"
            )
        ),
        "proposal_id": (
            promotion_request.get(
                "proposal_id"
            )
        ),
        "previous_champion": (
            current_champion
        ),
        "new_champion": (
            promoted_champion
        ),
        "revalidation_passed": True,
        "stale_champion_check_passed": True,
        "champion_mutation_performed": True,
        "idempotency_version": (
            PROMOTION_IDEMPOTENCY_VERSION
        ),
        "idempotent_replay": False,
        "transaction_executed": True,
        "audit_recorded": True,
        "audit_record_appended": True,
        "audit_record": audit_record,
        "rollback_executed": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "automatic_rollback_allowed": False,
    }
