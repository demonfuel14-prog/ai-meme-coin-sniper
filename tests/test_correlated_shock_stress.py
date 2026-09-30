from python.correlated_shock_stress import (
    apply_correlated_shock,
)


def test_correlated_crash_shock():
    result = apply_correlated_shock(
        [
            100,
            200,
            300,
        ],
        shock_pct=-25,
    )

    assert result.starting_value_usd == 600
    assert result.ending_value_usd == 450
    assert result.loss_pct == 25
