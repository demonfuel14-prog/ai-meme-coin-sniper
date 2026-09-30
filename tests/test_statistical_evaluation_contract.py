from dataclasses import FrozenInstanceError

import pytest

from python.statistical_evaluation_contract import (
    StatisticalEvaluationSafetyBoundary,
    statistical_evaluation_safety_boundary,
    validate_statistical_evaluation_boundary,
)


def test_default_boundary_validates():
    boundary = statistical_evaluation_safety_boundary()

    assert boundary.simulation_only is True
    assert boundary.evidence_only is True
    assert boundary.real_money_allowed is False
    assert boundary.wallet_authority_allowed is False
    assert boundary.live_order_authority_allowed is False

    assert validate_statistical_evaluation_boundary(boundary)


def test_boundary_is_immutable():
    boundary = statistical_evaluation_safety_boundary()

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
        "automatic_deployment_allowed",
    ),
)
def test_forbidden_authority_fails_closed(field):
    values = {
        "simulation_only": True,
        "evidence_only": True,
        "historical_analysis_allowed": True,
        "paper_evidence_analysis_allowed": True,
        "real_money_allowed": False,
        "wallet_authority_allowed": False,
        "live_order_authority_allowed": False,
        "leverage_allowed": False,
        "borrowing_allowed": False,
        "short_selling_allowed": False,
        "automatic_promotion_allowed": False,
        "automatic_rollback_allowed": False,
        "automatic_parameter_selection_allowed": False,
        "automatic_deployment_allowed": False,
    }

    values[field] = True

    with pytest.raises(ValueError):
        validate_statistical_evaluation_boundary(
            StatisticalEvaluationSafetyBoundary(**values)
        )
