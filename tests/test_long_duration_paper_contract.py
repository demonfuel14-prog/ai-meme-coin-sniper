from dataclasses import FrozenInstanceError

import pytest

from python.long_duration_paper_contract import (
    LONG_DURATION_PAPER_CONTRACT_VERSION,
    PaperSoakSafetyBoundary,
    paper_soak_safety_boundary,
    validate_paper_soak_safety_boundary,
)


def test_contract_version_is_stable():
    assert (
        LONG_DURATION_PAPER_CONTRACT_VERSION
        == "long_duration_paper_contract_v1"
    )


def test_default_boundary_is_simulation_only():
    boundary = paper_soak_safety_boundary()

    assert boundary.simulation_only is True
    assert boundary.historical_data_allowed is True
    assert boundary.paper_execution_allowed is True

    assert boundary.real_money_allowed is False
    assert boundary.wallet_authority_allowed is False
    assert boundary.live_order_authority_allowed is False

    assert boundary.leverage_allowed is False
    assert boundary.borrowing_allowed is False
    assert boundary.short_selling_allowed is False

    assert boundary.automatic_promotion_allowed is False
    assert boundary.automatic_rollback_allowed is False
    assert (
        boundary.automatic_parameter_selection_allowed
        is False
    )


def test_default_boundary_validates():
    assert (
        validate_paper_soak_safety_boundary()
        is True
    )


def test_contract_is_immutable():
    boundary = paper_soak_safety_boundary()

    with pytest.raises(FrozenInstanceError):
        boundary.simulation_only = False


@pytest.mark.parametrize(
    "field",
    (
        "real_money_allowed",
        "wallet_authority_allowed",
        "live_order_authority_allowed",
        "leverage_allowed",
        "borrowing_allowed",
        "short_selling_allowed",
        "automatic_promotion_allowed",
        "automatic_rollback_allowed",
        "automatic_parameter_selection_allowed",
    ),
)
def test_forbidden_authority_fails_closed(field):
    values = {
        "simulation_only": True,
        "historical_data_allowed": True,
        "paper_execution_allowed": True,
        "real_money_allowed": False,
        "wallet_authority_allowed": False,
        "live_order_authority_allowed": False,
        "leverage_allowed": False,
        "borrowing_allowed": False,
        "short_selling_allowed": False,
        "automatic_promotion_allowed": False,
        "automatic_rollback_allowed": False,
        "automatic_parameter_selection_allowed": False,
    }

    values[field] = True

    boundary = PaperSoakSafetyBoundary(
        **values
    )

    with pytest.raises(ValueError):
        validate_paper_soak_safety_boundary(
            boundary
        )


def test_simulation_only_cannot_be_disabled():
    boundary = PaperSoakSafetyBoundary(
        simulation_only=False
    )

    with pytest.raises(ValueError):
        validate_paper_soak_safety_boundary(
            boundary
        )


def test_historical_evaluation_cannot_be_disabled():
    boundary = PaperSoakSafetyBoundary(
        historical_data_allowed=False
    )

    with pytest.raises(ValueError):
        validate_paper_soak_safety_boundary(
            boundary
        )


def test_paper_execution_cannot_be_disabled():
    boundary = PaperSoakSafetyBoundary(
        paper_execution_allowed=False
    )

    with pytest.raises(ValueError):
        validate_paper_soak_safety_boundary(
            boundary
        )
