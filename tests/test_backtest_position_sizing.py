import pytest

from python.backtest_position_sizing import FixedDollarPositionSizer


def test_full_target_when_capital_available():
    result = FixedDollarPositionSizer().determine(
        available_cash_usd=1000.0,
        target_position_usd=100.0,
    )
    assert result.requested_usd == 100.0
    assert result.capital_limited is False


def test_position_is_reduced_when_cash_is_limited():
    result = FixedDollarPositionSizer().determine(
        available_cash_usd=50.0,
        target_position_usd=100.0,
    )
    assert result.requested_usd == pytest.approx(49.5)
    assert result.capital_limited is True


def test_fee_reserve_prevents_full_cash_allocation():
    result = FixedDollarPositionSizer(
        fee_reserve_fraction=0.01,
    ).determine(
        available_cash_usd=100.0,
        target_position_usd=100.0,
    )
    assert result.requested_usd == pytest.approx(99.0)


def test_negative_cash_fails_closed():
    with pytest.raises(ValueError):
        FixedDollarPositionSizer().determine(
            available_cash_usd=-1.0,
            target_position_usd=100.0,
        )