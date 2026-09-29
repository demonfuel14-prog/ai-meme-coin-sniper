"""Phase 5 protected Champion-promotion contract.

This module defines the lifecycle and safety boundaries for converting an
accepted Phase 4 Challenger into a new Champion.

It intentionally contains no persistence, file mutation, strategy mutation,
trading, or automatic promotion logic.
"""

from __future__ import annotations


CHAMPION_PROMOTION_CONTRACT_VERSION = (
    "champion_promotion_contract_v1"
)


# ---------------------------------------------------------------------------
# Promotion transaction lifecycle
# ---------------------------------------------------------------------------

# This intentionally matches the Phase 4 accepted-Challenger promotion state.
PROMOTION_TX_PENDING_MANUAL = (
    "PENDING_MANUAL_PROMOTION"
)

PROMOTION_TX_AUTHORIZED = "AUTHORIZED"

PROMOTION_TX_PREPARED = "PREPARED"

PROMOTION_TX_COMMITTING = "COMMITTING"

PROMOTION_TX_RECOVERY_REQUIRED = (
    "RECOVERY_REQUIRED"
)

PROMOTION_TX_COMPLETED = "COMPLETED"

PROMOTION_TX_CANCELLED = "CANCELLED"


PROMOTION_TRANSACTION_STATUSES = frozenset(
    {
        PROMOTION_TX_PENDING_MANUAL,
        PROMOTION_TX_AUTHORIZED,
        PROMOTION_TX_PREPARED,
        PROMOTION_TX_COMMITTING,
        PROMOTION_TX_RECOVERY_REQUIRED,
        PROMOTION_TX_COMPLETED,
        PROMOTION_TX_CANCELLED,
    }
)


ACTIVE_PROMOTION_STATUSES = frozenset(
    {
        PROMOTION_TX_PENDING_MANUAL,
        PROMOTION_TX_AUTHORIZED,
        PROMOTION_TX_PREPARED,
        PROMOTION_TX_COMMITTING,
        PROMOTION_TX_RECOVERY_REQUIRED,
    }
)


TERMINAL_PROMOTION_STATUSES = frozenset(
    {
        PROMOTION_TX_COMPLETED,
        PROMOTION_TX_CANCELLED,
    }
)


# ---------------------------------------------------------------------------
# Legal state transitions
#
# Same-state transitions are allowed so restart/recovery operations can be
# safely idempotent.
# ---------------------------------------------------------------------------

ALLOWED_PROMOTION_TRANSITIONS = {
    PROMOTION_TX_PENDING_MANUAL: frozenset(
        {
            PROMOTION_TX_PENDING_MANUAL,
            PROMOTION_TX_AUTHORIZED,
            PROMOTION_TX_CANCELLED,
        }
    ),
    PROMOTION_TX_AUTHORIZED: frozenset(
        {
            PROMOTION_TX_AUTHORIZED,
            PROMOTION_TX_PREPARED,
            PROMOTION_TX_CANCELLED,
        }
    ),
    PROMOTION_TX_PREPARED: frozenset(
        {
            PROMOTION_TX_PREPARED,
            PROMOTION_TX_COMMITTING,
            PROMOTION_TX_CANCELLED,
        }
    ),
    PROMOTION_TX_COMMITTING: frozenset(
        {
            PROMOTION_TX_COMMITTING,
            PROMOTION_TX_COMPLETED,
            PROMOTION_TX_RECOVERY_REQUIRED,
        }
    ),
    PROMOTION_TX_RECOVERY_REQUIRED: frozenset(
        {
            PROMOTION_TX_RECOVERY_REQUIRED,
            PROMOTION_TX_COMMITTING,
            PROMOTION_TX_COMPLETED,
        }
    ),
    PROMOTION_TX_COMPLETED: frozenset(
        {
            PROMOTION_TX_COMPLETED,
        }
    ),
    PROMOTION_TX_CANCELLED: frozenset(
        {
            PROMOTION_TX_CANCELLED,
        }
    ),
}


def is_valid_promotion_transition(
    current_status: str,
    next_status: str,
) -> bool:
    """Return whether a promotion lifecycle transition is legal."""

    allowed = ALLOWED_PROMOTION_TRANSITIONS.get(
        current_status
    )

    if allowed is None:
        return False

    return next_status in allowed


def is_terminal_promotion_status(
    status: str,
) -> bool:
    """Return whether a promotion transaction is terminal."""

    return status in TERMINAL_PROMOTION_STATUSES


# ---------------------------------------------------------------------------
# Authorization contract
# ---------------------------------------------------------------------------

REQUIRED_PROMOTION_AUTHORIZATION_FACTS = frozenset(
    {
        "manual_approval",
        "accepted_experiment",
        "manual_gate_authorized",
        "champion_version_matches",
        "parameter_snapshot_matches",
    }
)


def promotion_authorization_ready(
    *,
    manual_approval: bool,
    accepted_experiment: bool,
    manual_gate_authorized: bool,
    champion_version_matches: bool,
    parameter_snapshot_matches: bool,
) -> bool:
    """Return whether the contract permits authorization to proceed.

    This function does not perform promotion and does not mutate anything.
    Each required fact must be the literal boolean True. Truthy substitutes
    are intentionally rejected.
    """

    required = (
        manual_approval,
        accepted_experiment,
        manual_gate_authorized,
        champion_version_matches,
        parameter_snapshot_matches,
    )

    return all(
        value is True
        for value in required
    )


# ---------------------------------------------------------------------------
# Phase 5 safety boundaries
# ---------------------------------------------------------------------------

# Promotion may never happen merely because an experiment was accepted.
AUTOMATIC_CHAMPION_PROMOTION_ALLOWED = False

# Promotion requires an explicit human-authorized path.
PROMOTION_REQUIRES_MANUAL_APPROVAL = True

# The source Challenger must have an accepted Phase 4 experiment.
PROMOTION_REQUIRES_ACCEPTED_EXPERIMENT = True

# The Champion used by the experiment must still be the current Champion.
PROMOTION_REQUIRES_CURRENT_CHAMPION_MATCH = True

# The exact accepted Challenger parameter snapshot must still match.
PROMOTION_REQUIRES_PARAMETER_MATCH = True

# Unattended/background promotion is prohibited.
UNATTENDED_PROMOTION_ALLOWED = False

# Phase 5 still does not enable real-money execution.
REAL_MONEY_EXECUTION_ALLOWED = False

# Rollback will also remain explicitly manual when implemented later.
AUTOMATIC_ROLLBACK_ALLOWED = False
ROLLBACK_REQUIRES_MANUAL_APPROVAL = True