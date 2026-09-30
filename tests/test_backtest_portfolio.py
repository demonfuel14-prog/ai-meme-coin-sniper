import pytest

from python.backtest_execution_adapter import BacktestExecutionOutcome
from python.backtest_portfolio import BacktestPortfolio


def execution(side, *, price=1.0, quantity=100.0, gross=100.0, fees=0.31):
    cash = -(gross + fees) if side == "buy" else gross - fees

    return BacktestExecutionOutcome(
        simulation_seed=1,
        success=True,
        side=side,
        requested_usd=gross,
        filled_usd=gross,
        market_price=price,
        execution_price=price,
        slippage_pct=0.0,
        trading_fee_usd=max(fees - 0.01, 0.0),
        network_fee_usd=0.01,
        latency_ms=100,
        latency_price_move_pct=0.0,
        delayed_market_price=price,
        token_amount=quantity,
        total_fees_usd=fees,
        cash_change_usd=cash,
        partial_fill=False,
        failure_reason=None,
    )


def test_buy_reduces_cash_and_creates_position():
    portfolio = BacktestPortfolio(1000.0)

    portfolio.apply_buy(
        address="token",
        symbol="TOK",
        timestamp="2026-01-01T00:00:00Z",
        execution=execution("buy"),
    )

    assert portfolio.cash_usd == pytest.approx(899.69)
    assert "token" in portfolio.positions


def test_mark_to_market_equity():
    portfolio = BacktestPortfolio(1000.0)

    portfolio.apply_buy(
        address="token",
        symbol="TOK",
        timestamp="2026-01-01T00:00:00Z",
        execution=execution("buy"),
    )

    assert portfolio.equity_usd({"token": 1.2}) == pytest.approx(1019.69)


def test_full_sell_closes_position():
    portfolio = BacktestPortfolio(1000.0)

    portfolio.apply_buy(
        address="token",
        symbol="TOK",
        timestamp="2026-01-01T00:00:00Z",
        execution=execution("buy"),
    )

    result = portfolio.apply_sell(
        address="token",
        execution=execution(
            "sell",
            price=1.2,
            quantity=100.0,
            gross=120.0,
            fees=0.37,
        ),
    )

    assert result.closed is True
    assert "token" not in portfolio.positions
    assert portfolio.closed_positions == 1
    assert portfolio.cash_usd == pytest.approx(1019.32)
    assert portfolio.realized_pnl_usd == pytest.approx(19.32)


def test_failed_transaction_fee_is_accounted_for():
    portfolio = BacktestPortfolio(1000.0)

    failed = BacktestExecutionOutcome(
        simulation_seed=1,
        success=False,
        side="buy",
        requested_usd=100.0,
        filled_usd=0.0,
        market_price=1.0,
        execution_price=None,
        slippage_pct=0.0,
        trading_fee_usd=0.0,
        network_fee_usd=0.01,
        latency_ms=100,
        latency_price_move_pct=0.0,
        delayed_market_price=None,
        token_amount=0.0,
        total_fees_usd=0.01,
        cash_change_usd=-0.01,
        partial_fill=False,
        failure_reason="transaction_failed",
    )

    portfolio.apply_failed_execution(failed)
    assert portfolio.cash_usd == pytest.approx(999.99)