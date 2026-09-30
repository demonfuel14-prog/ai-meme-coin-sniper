from dataclasses import dataclass


LONG_DURATION_PAPER_CONTRACT_VERSION = (
    "long_duration_paper_contract_v1"
)


@dataclass(frozen=True)
class PaperSoakSafetyBoundary:
    """
    Permanent authority boundary for Phase 13.

    Phase 13 evaluates long-duration behavior using historical
    and simulated paper-trading evidence only.

    This contract does not grant live execution authority.
    """

    simulation_only: bool = True
    historical_data_allowed: bool = True
    paper_execution_allowed: bool = True

    real_money_allowed: bool = False
    wallet_authority_allowed: bool = False
    live_order_authority_allowed: bool = False

    leverage_allowed: bool = False
    borrowing_allowed: bool = False
    short_selling_allowed: bool = False

    automatic_promotion_allowed: bool = False
    automatic_rollback_allowed: bool = False
    automatic_parameter_selection_allowed: bool = False


def paper_soak_safety_boundary():
    """
    Return the immutable Phase 13 authority boundary.
    """

    return PaperSoakSafetyBoundary()


def validate_paper_soak_safety_boundary(boundary=None):
    """
    Fail closed if the Phase 13 authority boundary is weakened.
    """

    boundary = (
        boundary
        if boundary is not None
        else paper_soak_safety_boundary()
    )

    if boundary.simulation_only is not True:
        raise ValueError(
            "Phase 13 must remain simulation-only"
        )

    if boundary.historical_data_allowed is not True:
        raise ValueError(
            "historical-data evaluation must remain available"
        )

    if boundary.paper_execution_allowed is not True:
        raise ValueError(
            "paper execution must remain available"
        )

    forbidden_authority = {
        "real_money_allowed":
            boundary.real_money_allowed,
        "wallet_authority_allowed":
            boundary.wallet_authority_allowed,
        "live_order_authority_allowed":
            boundary.live_order_authority_allowed,
        "leverage_allowed":
            boundary.leverage_allowed,
        "borrowing_allowed":
            boundary.borrowing_allowed,
        "short_selling_allowed":
            boundary.short_selling_allowed,
        "automatic_promotion_allowed":
            boundary.automatic_promotion_allowed,
        "automatic_rollback_allowed":
            boundary.automatic_rollback_allowed,
        "automatic_parameter_selection_allowed":
            boundary.automatic_parameter_selection_allowed,
    }

    enabled = tuple(
        name
        for name, value in forbidden_authority.items()
        if value is not False
    )

    if enabled:
        raise ValueError(
            "Phase 13 forbidden authority enabled: "
            + ", ".join(enabled)
        )

    return True
