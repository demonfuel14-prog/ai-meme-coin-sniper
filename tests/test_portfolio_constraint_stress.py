from python.portfolio_constraint_stress import (
    evaluate_portfolio_constraints,
)


def test_portfolio_constraints_fail_closed():
    result = evaluate_portfolio_constraints(
        total_equity_usd=1000,
        gross_exposure_usd=800,
        cash_usd=200,
        max_exposure_pct=70,
        min_cash_reserve_pct=25,
    )

    assert result.exposure_ok is False
    assert result.reserve_ok is False
