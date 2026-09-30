from python.stress_failure_contract import (
    safety_boundary,
)


def test_phase12_safety_boundary_is_fail_closed():
    boundary = safety_boundary()

    assert boundary.simulation_only is True
    assert boundary.real_money_allowed is False
    assert boundary.wallet_authority_allowed is False
    assert boundary.live_order_authority_allowed is False
    assert boundary.leverage_allowed is False
    assert boundary.borrowing_allowed is False
    assert boundary.automatic_promotion_allowed is False
    assert boundary.automatic_rollback_allowed is False
