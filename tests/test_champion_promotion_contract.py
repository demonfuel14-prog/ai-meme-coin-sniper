import pytest

from python.champion_promotion_contract import (
    ACTIVE_PROMOTION_STATUSES,
    ALLOWED_PROMOTION_TRANSITIONS,
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
    AUTOMATIC_ROLLBACK_ALLOWED,
    CHAMPION_PROMOTION_CONTRACT_VERSION,
    PROMOTION_REQUIRES_ACCEPTED_EXPERIMENT,
    PROMOTION_REQUIRES_CURRENT_CHAMPION_MATCH,
    PROMOTION_REQUIRES_MANUAL_APPROVAL,
    PROMOTION_REQUIRES_PARAMETER_MATCH,
    PROMOTION_TRANSACTION_STATUSES,
    PROMOTION_TX_AUTHORIZED,
    PROMOTION_TX_CANCELLED,
    PROMOTION_TX_COMMITTING,
    PROMOTION_TX_COMPLETED,
    PROMOTION_TX_PENDING_MANUAL,
    PROMOTION_TX_PREPARED,
    PROMOTION_TX_RECOVERY_REQUIRED,
    REAL_MONEY_EXECUTION_ALLOWED,
    REQUIRED_PROMOTION_AUTHORIZATION_FACTS,
    ROLLBACK_REQUIRES_MANUAL_APPROVAL,
    TERMINAL_PROMOTION_STATUSES,
    UNATTENDED_PROMOTION_ALLOWED,
    is_terminal_promotion_status,
    is_valid_promotion_transition,
    promotion_authorization_ready,
)
from python.experiment_contract import (
    PROMOTION_STATUS_PENDING_MANUAL,
)


def test_contract_version():
    assert (
        CHAMPION_PROMOTION_CONTRACT_VERSION
        == "champion_promotion_contract_v1"
    )


def test_phase5_intake_matches_phase4_manual_promotion_state():
    assert (
        PROMOTION_TX_PENDING_MANUAL
        == PROMOTION_STATUS_PENDING_MANUAL
    )


def test_promotion_statuses_are_unique_and_complete():
    expected = {
        PROMOTION_TX_PENDING_MANUAL,
        PROMOTION_TX_AUTHORIZED,
        PROMOTION_TX_PREPARED,
        PROMOTION_TX_COMMITTING,
        PROMOTION_TX_RECOVERY_REQUIRED,
        PROMOTION_TX_COMPLETED,
        PROMOTION_TX_CANCELLED,
    }

    assert PROMOTION_TRANSACTION_STATUSES == expected
    assert len(PROMOTION_TRANSACTION_STATUSES) == 7


def test_active_and_terminal_statuses_do_not_overlap():
    assert (
        ACTIVE_PROMOTION_STATUSES
        & TERMINAL_PROMOTION_STATUSES
        == set()
    )

    assert (
        ACTIVE_PROMOTION_STATUSES
        | TERMINAL_PROMOTION_STATUSES
        == PROMOTION_TRANSACTION_STATUSES
    )


@pytest.mark.parametrize(
    ("current_status", "next_status"),
    [
        (
            PROMOTION_TX_PENDING_MANUAL,
            PROMOTION_TX_PENDING_MANUAL,
        ),
        (
            PROMOTION_TX_PENDING_MANUAL,
            PROMOTION_TX_AUTHORIZED,
        ),
        (
            PROMOTION_TX_PENDING_MANUAL,
            PROMOTION_TX_CANCELLED,
        ),
        (
            PROMOTION_TX_AUTHORIZED,
            PROMOTION_TX_AUTHORIZED,
        ),
        (
            PROMOTION_TX_AUTHORIZED,
            PROMOTION_TX_PREPARED,
        ),
        (
            PROMOTION_TX_AUTHORIZED,
            PROMOTION_TX_CANCELLED,
        ),
        (
            PROMOTION_TX_PREPARED,
            PROMOTION_TX_PREPARED,
        ),
        (
            PROMOTION_TX_PREPARED,
            PROMOTION_TX_COMMITTING,
        ),
        (
            PROMOTION_TX_PREPARED,
            PROMOTION_TX_CANCELLED,
        ),
        (
            PROMOTION_TX_COMMITTING,
            PROMOTION_TX_COMMITTING,
        ),
        (
            PROMOTION_TX_COMMITTING,
            PROMOTION_TX_COMPLETED,
        ),
        (
            PROMOTION_TX_COMMITTING,
            PROMOTION_TX_RECOVERY_REQUIRED,
        ),
        (
            PROMOTION_TX_RECOVERY_REQUIRED,
            PROMOTION_TX_RECOVERY_REQUIRED,
        ),
        (
            PROMOTION_TX_RECOVERY_REQUIRED,
            PROMOTION_TX_COMMITTING,
        ),
        (
            PROMOTION_TX_RECOVERY_REQUIRED,
            PROMOTION_TX_COMPLETED,
        ),
        (
            PROMOTION_TX_COMPLETED,
            PROMOTION_TX_COMPLETED,
        ),
        (
            PROMOTION_TX_CANCELLED,
            PROMOTION_TX_CANCELLED,
        ),
    ],
)
def test_allowed_promotion_transitions(
    current_status,
    next_status,
):
    assert is_valid_promotion_transition(
        current_status,
        next_status,
    )


@pytest.mark.parametrize(
    ("current_status", "next_status"),
    [
        (
            PROMOTION_TX_PENDING_MANUAL,
            PROMOTION_TX_PREPARED,
        ),
        (
            PROMOTION_TX_PENDING_MANUAL,
            PROMOTION_TX_COMMITTING,
        ),
        (
            PROMOTION_TX_PENDING_MANUAL,
            PROMOTION_TX_COMPLETED,
        ),
        (
            PROMOTION_TX_AUTHORIZED,
            PROMOTION_TX_COMPLETED,
        ),
        (
            PROMOTION_TX_PREPARED,
            PROMOTION_TX_COMPLETED,
        ),
        (
            PROMOTION_TX_COMMITTING,
            PROMOTION_TX_CANCELLED,
        ),
        (
            PROMOTION_TX_RECOVERY_REQUIRED,
            PROMOTION_TX_CANCELLED,
        ),
        (
            PROMOTION_TX_COMPLETED,
            PROMOTION_TX_AUTHORIZED,
        ),
        (
            PROMOTION_TX_COMPLETED,
            PROMOTION_TX_COMMITTING,
        ),
        (
            PROMOTION_TX_CANCELLED,
            PROMOTION_TX_AUTHORIZED,
        ),
        (
            "UNKNOWN",
            PROMOTION_TX_AUTHORIZED,
        ),
    ],
)
def test_illegal_promotion_transitions_fail_closed(
    current_status,
    next_status,
):
    assert not is_valid_promotion_transition(
        current_status,
        next_status,
    )


def test_terminal_status_detection():
    assert is_terminal_promotion_status(
        PROMOTION_TX_COMPLETED
    )

    assert is_terminal_promotion_status(
        PROMOTION_TX_CANCELLED
    )

    assert not is_terminal_promotion_status(
        PROMOTION_TX_PENDING_MANUAL
    )

    assert not is_terminal_promotion_status(
        PROMOTION_TX_RECOVERY_REQUIRED
    )

    assert not is_terminal_promotion_status(
        "UNKNOWN"
    )


def test_authorization_requirements_are_explicit():
    assert REQUIRED_PROMOTION_AUTHORIZATION_FACTS == {
        "manual_approval",
        "accepted_experiment",
        "manual_gate_authorized",
        "champion_version_matches",
        "parameter_snapshot_matches",
    }


def test_authorization_ready_only_when_every_requirement_is_true():
    assert promotion_authorization_ready(
        manual_approval=True,
        accepted_experiment=True,
        manual_gate_authorized=True,
        champion_version_matches=True,
        parameter_snapshot_matches=True,
    )


@pytest.mark.parametrize(
    "missing_requirement",
    [
        "manual_approval",
        "accepted_experiment",
        "manual_gate_authorized",
        "champion_version_matches",
        "parameter_snapshot_matches",
    ],
)
def test_authorization_fails_when_any_requirement_is_false(
    missing_requirement,
):
    values = {
        "manual_approval": True,
        "accepted_experiment": True,
        "manual_gate_authorized": True,
        "champion_version_matches": True,
        "parameter_snapshot_matches": True,
    }

    values[missing_requirement] = False

    assert not promotion_authorization_ready(
        **values
    )


@pytest.mark.parametrize(
    "truthy_value",
    [
        1,
        "true",
        "yes",
        object(),
    ],
)
def test_authorization_rejects_truthy_non_boolean_values(
    truthy_value,
):
    assert not promotion_authorization_ready(
        manual_approval=truthy_value,
        accepted_experiment=True,
        manual_gate_authorized=True,
        champion_version_matches=True,
        parameter_snapshot_matches=True,
    )


def test_phase5_promotion_safety_boundaries():
    assert (
        AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        is False
    )

    assert (
        PROMOTION_REQUIRES_MANUAL_APPROVAL
        is True
    )

    assert (
        PROMOTION_REQUIRES_ACCEPTED_EXPERIMENT
        is True
    )

    assert (
        PROMOTION_REQUIRES_CURRENT_CHAMPION_MATCH
        is True
    )

    assert (
        PROMOTION_REQUIRES_PARAMETER_MATCH
        is True
    )

    assert UNATTENDED_PROMOTION_ALLOWED is False

    assert REAL_MONEY_EXECUTION_ALLOWED is False


def test_phase5_rollback_safety_boundaries():
    assert AUTOMATIC_ROLLBACK_ALLOWED is False

    assert (
        ROLLBACK_REQUIRES_MANUAL_APPROVAL
        is True
    )


def test_every_defined_status_has_transition_rules():
    assert (
        set(ALLOWED_PROMOTION_TRANSITIONS)
        == PROMOTION_TRANSACTION_STATUSES
    )


def test_terminal_states_cannot_restart_promotion():
    for terminal_status in (
        PROMOTION_TX_COMPLETED,
        PROMOTION_TX_CANCELLED,
    ):
        allowed = ALLOWED_PROMOTION_TRANSITIONS[
            terminal_status
        ]

        assert allowed == {
            terminal_status
        }