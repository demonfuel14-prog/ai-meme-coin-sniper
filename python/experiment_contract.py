"""Phase 4 Challenger Experiment Engine contract.

This module defines the stable lifecycle and safety boundaries used by the
Challenger Experiment Engine. It contains no persistence or trading logic.
"""

EXPERIMENT_CONTRACT_VERSION = "phase4_experiment_contract_v1"


# Challenger test lifecycle
TEST_STATUS_TESTING = "TESTING"
TEST_STATUS_DRAINING = "DRAINING"
TEST_STATUS_EVALUATION_READY = "EVALUATION_READY"
TEST_STATUS_DECIDED = "DECIDED"
TEST_STATUS_STALE_CHAMPION = "STALE_CHAMPION"

ACTIVE_TEST_STATUSES = frozenset(
    {
        TEST_STATUS_TESTING,
        TEST_STATUS_DRAINING,
        TEST_STATUS_EVALUATION_READY,
    }
)

TERMINAL_TEST_STATUSES = frozenset(
    {
        TEST_STATUS_DECIDED,
        TEST_STATUS_STALE_CHAMPION,
    }
)


# Experiment decisions
DECISION_PENDING = "PENDING"
DECISION_ACCEPTED = "ACCEPTED"
DECISION_REJECTED = "REJECTED"

FINAL_DECISIONS = frozenset(
    {
        DECISION_ACCEPTED,
        DECISION_REJECTED,
    }
)


# Proposal lifecycle
PROPOSAL_STATUS_PROPOSED = "PROPOSED"
PROPOSAL_STATUS_TESTING = "TESTING"
PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION = (
    "ACCEPTED_PENDING_PROMOTION"
)
PROPOSAL_STATUS_REJECTED = "REJECTED"


# Promotion lifecycle
PROMOTION_STATUS_PENDING_MANUAL = (
    "PENDING_MANUAL_PROMOTION"
)
PROMOTION_STATUS_NOT_APPLICABLE = "NOT_APPLICABLE"


# Phase 4 safety boundaries
AUTOMATIC_PROMOTION_ALLOWED = False
REAL_MONEY_EXECUTION_ALLOWED = False
EXPERIMENT_CAN_MUTATE_CHAMPION = False


# Forward lifecycle transitions.
# Same-state transitions are permitted for restart-safe/idempotent recovery.
ALLOWED_TEST_TRANSITIONS = {
    TEST_STATUS_TESTING: frozenset(
        {
            TEST_STATUS_TESTING,
            TEST_STATUS_DRAINING,
            TEST_STATUS_STALE_CHAMPION,
        }
    ),
    TEST_STATUS_DRAINING: frozenset(
        {
            TEST_STATUS_DRAINING,
            TEST_STATUS_EVALUATION_READY,
            TEST_STATUS_STALE_CHAMPION,
        }
    ),
    TEST_STATUS_EVALUATION_READY: frozenset(
        {
            TEST_STATUS_EVALUATION_READY,
            TEST_STATUS_DECIDED,
            TEST_STATUS_STALE_CHAMPION,
        }
    ),
    TEST_STATUS_DECIDED: frozenset(
        {
            TEST_STATUS_DECIDED,
        }
    ),
    TEST_STATUS_STALE_CHAMPION: frozenset(
        {
            TEST_STATUS_STALE_CHAMPION,
        }
    ),
}


def is_valid_test_transition(
    current_status: str,
    next_status: str,
) -> bool:
    """Return whether a Challenger test state transition is allowed."""
    allowed = ALLOWED_TEST_TRANSITIONS.get(current_status)

    if allowed is None:
        return False

    return next_status in allowed


def promotion_status_for_decision(decision: str) -> str:
    """Return the protected promotion status for a final decision."""
    if decision == DECISION_ACCEPTED:
        return PROMOTION_STATUS_PENDING_MANUAL

    if decision == DECISION_REJECTED:
        return PROMOTION_STATUS_NOT_APPLICABLE

    raise ValueError(
        f"Unsupported final experiment decision: {decision!r}"
    )


def proposal_status_for_decision(decision: str) -> str:
    """Return the proposal status associated with a final decision."""
    if decision == DECISION_ACCEPTED:
        return PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION

    if decision == DECISION_REJECTED:
        return PROPOSAL_STATUS_REJECTED

    raise ValueError(
        f"Unsupported final experiment decision: {decision!r}"
    )