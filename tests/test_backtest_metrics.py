import pytest

from python.backtest_metrics import calculate_backtest_metrics


def test_profit_metrics():
    result = calculate_backtest_metrics(
        starting_balance_usd=1000.0,
        ending_equity_usd=1030.0,
        closed_trade_pnls=[20.0, -10.0, 20.0],
    )

    assert result.trade_count == 3
    assert result.winning_trades == 2
    assert result.losing_trades == 1
    assert result.win_rate_pct == pytest.approx(66.6666666667)
    assert result.gross_profit_usd == 40.0
    assert result.gross_loss_usd == 10.0
    assert result.profit_factor == 4.0
    assert result.expectancy_usd == 10.0


def test_drawdown_uses_closed_trade_equity():
    result = calculate_backtest_metrics(
        starting_balance_usd=1000.0,
        ending_equity_usd=990.0,
        closed_trade_pnls=[50.0, -100.0, 40.0],
    )

    assert result.closed_trade_equity_curve == (
        1000.0,
        1050.0,
        950.0,
        990.0,
    )
    assert result.max_closed_trade_drawdown_usd == 100.0
    assert result.max_closed_trade_drawdown_pct == pytest.approx(
        100 / 1050 * 100
    )


def test_no_losses_has_no_fabricated_profit_factor():
    result = calculate_backtest_metrics(
        starting_balance_usd=1000.0,
        ending_equity_usd=1020.0,
        closed_trade_pnls=[20.0],
    )
    assert result.profit_factor is None


def test_zero_trades():
    result = calculate_backtest_metrics(
        starting_balance_usd=1000.0,
        ending_equity_usd=1000.0,
        closed_trade_pnls=[],
    )
    assert result.trade_count == 0
    assert result.win_rate_pct == 0
    assert result.expectancy_usd == 0


def test_explicit_realized_pnl_includes_partial_realization():
    result = calculate_backtest_metrics(
        starting_balance_usd=1000.0,
        ending_equity_usd=1015.0,
        closed_trade_pnls=[10.0],
        realized_pnl_usd=15.0,
    )

    assert result.realized_pnl_usd == 15.0
    assert result.trade_count == 1
    assert result.expectancy_usd == 10.0
