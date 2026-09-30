import pytest

from python.position_loss_budget import (
    calculate_loss_budget_cap,
)


def test_two_percent_risk_with_ten_percent_stop():
    result = calculate_loss_budget_cap(
        equity_usd=1000,
        stop_loss_pct=10,
    )

    assert result == 200


def test_two_percent_risk_with_five_percent_stop():
    result = calculate_loss_budget_cap(
        equity_usd=1000,
        stop_loss_pct=5,
    )

    assert result == 400


def test_zero_equity_returns_zero():
    assert calculate_loss_budget_cap(
        equity_usd=0,
        stop_loss_pct=10,
    ) == 0


def test_invalid_stop_rejected():
    with pytest.raises(ValueError):
        calculate_loss_budget_cap(
            equity_usd=1000,
            stop_loss_pct=0,
        )
