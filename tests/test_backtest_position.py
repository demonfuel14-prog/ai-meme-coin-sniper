import pytest

from python.backtest_execution_adapter import BacktestExecutionOutcome
from python.backtest_position import open_position, apply_sell


def execution(**updates):
    values = dict(
        simulation_seed=1,
        success=True,
        side="buy",
        requested_usd=100.0,
        filled_usd=100.0,
        market_price=1.0,
        execution_price=1.0,
        slippage_pct=0.0,
        trading_fee_usd=0.30,
        network_fee_usd=0.01,
        latency_ms=100,
        latency_price_move_pct=0.0,
        delayed_market_price=1.0,
        token_amount=100.0,
        total_fees_usd=0.31,
        cash_change_usd=-100.31,
        partial_fill=False,
        failure_reason=None,
    )
    values.update(updates)
    return BacktestExecutionOutcome(**values)


def test_buy_preserves_original_cost_basis():
    position = open_position(
        address="token",
        symbol="TOK",
        timestamp="2026-01-01T00:00:00Z",
        execution=execution(),
    )
    assert position.initial_cost_basis_usd == pytest.approx(100.31)
    assert position.remaining_cost_basis_usd == pytest.approx(100.31)


def test_partial_exit_releases_only_proportional_basis():
    position = open_position(
        address="token",
        symbol="TOK",
        timestamp="2026-01-01T00:00:00Z",
        execution=execution(),
    )

    sell = execution(
        side="sell",
        requested_usd=45.0,
        filled_usd=45.0,
        market_price=0.9,
        execution_price=0.9,
        trading_fee_usd=0.135,
        total_fees_usd=0.145,
        cash_change_usd=44.855,
        token_amount=50.0,
    )

    result = apply_sell(position, sell)

    assert result.closed is False
    assert result.sold_quantity == pytest.approx(50.0)
    assert result.position.quantity == pytest.approx(50.0)
    assert result.released_cost_basis_usd == pytest.approx(50.155)
    assert result.position.remaining_cost_basis_usd == pytest.approx(50.155)
    assert result.position.initial_cost_basis_usd == pytest.approx(100.31)


def test_final_return_keeps_original_basis_history():
    position = open_position(
        address="token",
        symbol="TOK",
        timestamp="2026-01-01T00:00:00Z",
        execution=execution(),
    )

    first = apply_sell(
        position,
        execution(
            side="sell",
            requested_usd=45.0,
            filled_usd=45.0,
            market_price=0.9,
            execution_price=0.9,
            trading_fee_usd=0.135,
            total_fees_usd=0.145,
            cash_change_usd=44.855,
            token_amount=50.0,
        ),
    )

    second = apply_sell(
        first.position,
        execution(
            side="sell",
            requested_usd=60.0,
            filled_usd=60.0,
            market_price=1.2,
            execution_price=1.2,
            trading_fee_usd=0.18,
            total_fees_usd=0.19,
            cash_change_usd=59.81,
            token_amount=50.0,
        ),
    )

    assert second.closed is True
    assert second.position.quantity == 0
    assert second.position.remaining_cost_basis_usd == 0
    assert second.position.initial_cost_basis_usd == pytest.approx(100.31)
    assert second.position.realized_pnl_usd == pytest.approx(4.355)