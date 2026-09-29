import pytest

from python.experiment_contract import (
    ACTIVE_TEST_STATUSES,
    AUTOMATIC_PROMOTION_ALLOWED,
    DECISION_ACCEPTED,
    DECISION_REJECTED,
    EXPERIMENT_CAN_MUTATE_CHAMPION,
    EXPERIMENT_CONTRACT_VERSION,
    PROMOTION_STATUS_NOT_APPLICABLE,
    PROMOTION_STATUS_PENDING_MANUAL,
    PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION,
    PROPOSAL_STATUS_REJECTED,
    REAL_MONEY_EXECUTION_ALLOWED,
    TERMINAL_TEST_STATUSES,
    TEST_STATUS_DECIDED,
    TEST_STATUS_DRAINING,
    TEST_STATUS_EVALUATION_READY,
    TEST_STATUS_TESTING,
    is_valid_test_transition,
    promotion_status_for_decision,
    proposal_status_for_decision,
    TEST_STATUS_STALE_CHAMPION,
)


def test_contract_version_is_frozen():
    assert (
        EXPERIMENT_CONTRACT_VERSION
        == "phase4_experiment_contract_v1"
    )


def test_active_and_terminal_statuses_are_explicit():
    assert ACTIVE_TEST_STATUSES == {
        TEST_STATUS_TESTING,
        TEST_STATUS_DRAINING,
        TEST_STATUS_EVALUATION_READY,
    }

    assert TERMINAL_TEST_STATUSES == {
        TEST_STATUS_DECIDED,
        TEST_STATUS_STALE_CHAMPION,
    }


@pytest.mark.parametrize(
    ("current_status", "next_status"),
    [
        (TEST_STATUS_TESTING, TEST_STATUS_TESTING),
        (TEST_STATUS_TESTING, TEST_STATUS_DRAINING),
        (TEST_STATUS_DRAINING, TEST_STATUS_DRAINING),
        (
            TEST_STATUS_DRAINING,
            TEST_STATUS_EVALUATION_READY,
        ),
        (
            TEST_STATUS_EVALUATION_READY,
            TEST_STATUS_EVALUATION_READY,
        ),
        (
            TEST_STATUS_EVALUATION_READY,
            TEST_STATUS_DECIDED,
        ),
        (TEST_STATUS_DECIDED, TEST_STATUS_DECIDED),
    ],
)
def test_allowed_lifecycle_transitions(
    current_status,
    next_status,
):
    assert is_valid_test_transition(
        current_status,
        next_status,
    )


@pytest.mark.parametrize(
    ("current_status", "next_status"),
    [
        (TEST_STATUS_TESTING, TEST_STATUS_EVALUATION_READY),
        (TEST_STATUS_TESTING, TEST_STATUS_DECIDED),
        (TEST_STATUS_DRAINING, TEST_STATUS_TESTING),
        (
            TEST_STATUS_EVALUATION_READY,
            TEST_STATUS_DRAINING,
        ),
        (TEST_STATUS_DECIDED, TEST_STATUS_TESTING),
        (TEST_STATUS_DECIDED, TEST_STATUS_DRAINING),
        (
            TEST_STATUS_DECIDED,
            TEST_STATUS_EVALUATION_READY,
        ),
        ("UNKNOWN", TEST_STATUS_TESTING),
    ],
)
def test_illegal_lifecycle_transitions_are_rejected(
    current_status,
    next_status,
):
    assert not is_valid_test_transition(
        current_status,
        next_status,
    )


def test_accepted_decision_requires_manual_promotion():
    assert (
        promotion_status_for_decision(DECISION_ACCEPTED)
        == PROMOTION_STATUS_PENDING_MANUAL
    )

    assert (
        proposal_status_for_decision(DECISION_ACCEPTED)
        == PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION
    )


def test_rejected_decision_has_no_promotion_path():
    assert (
        promotion_status_for_decision(DECISION_REJECTED)
        == PROMOTION_STATUS_NOT_APPLICABLE
    )

    assert (
        proposal_status_for_decision(DECISION_REJECTED)
        == PROPOSAL_STATUS_REJECTED
    )


@pytest.mark.parametrize(
    "decision",
    [
        "PENDING",
        "UNKNOWN",
        "",
    ],
)
def test_nonfinal_decisions_cannot_create_final_statuses(
    decision,
):
    with pytest.raises(ValueError):
        promotion_status_for_decision(decision)

    with pytest.raises(ValueError):
        proposal_status_for_decision(decision)


def test_phase4_safety_boundaries_are_fail_closed():
    assert AUTOMATIC_PROMOTION_ALLOWED is False
    assert REAL_MONEY_EXECUTION_ALLOWED is False
    assert EXPERIMENT_CAN_MUTATE_CHAMPION is False

@pytest.mark.parametrize(
    "active_status",
    [
        TEST_STATUS_TESTING,
        TEST_STATUS_DRAINING,
        TEST_STATUS_EVALUATION_READY,
    ],
)
def test_active_tests_can_be_invalidated_by_champion_promotion(
    active_status,
):
    assert is_valid_test_transition(
        active_status,
        TEST_STATUS_STALE_CHAMPION,
    )


def test_stale_champion_status_is_terminal_and_restart_safe():
    assert is_valid_test_transition(
        TEST_STATUS_STALE_CHAMPION,
        TEST_STATUS_STALE_CHAMPION,
    )

    assert not is_valid_test_transition(
        TEST_STATUS_STALE_CHAMPION,
        TEST_STATUS_TESTING,
    )

    assert not is_valid_test_transition(
        TEST_STATUS_STALE_CHAMPION,
        TEST_STATUS_DRAINING,
    )

    assert not is_valid_test_transition(
        TEST_STATUS_STALE_CHAMPION,
        TEST_STATUS_EVALUATION_READY,
    )

    assert not is_valid_test_transition(
        TEST_STATUS_STALE_CHAMPION,
        TEST_STATUS_DECIDED,
    )

    assert not is_valid_test_transition(
        TEST_STATUS_DECIDED,
        TEST_STATUS_STALE_CHAMPION,
    )
