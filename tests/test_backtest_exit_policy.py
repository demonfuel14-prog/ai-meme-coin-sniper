from python.backtest_exit_policy import BacktestExitPolicy


def test_no_exit_inside_band():
    result = BacktestExitPolicy().evaluate(
        entry_price=100.0,
        current_price=105.0,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
    )
    assert result.should_exit is False
    assert result.reason is None


def test_stop_loss_boundary():
    result = BacktestExitPolicy().evaluate(
        entry_price=100.0,
        current_price=92.5,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
    )
    assert result.should_exit is True
    assert result.reason == "simulated stop-loss"


def test_take_profit_boundary():
    result = BacktestExitPolicy().evaluate(
        entry_price=100.0,
        current_price=120.0,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
    )
    assert result.should_exit is True
    assert result.reason == "simulated take-profit"


def test_variation_changes_exit_boundary():
    policy = BacktestExitPolicy()

    conservative = policy.evaluate(
        entry_price=100.0,
        current_price=90.0,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
    )

    wider = policy.evaluate(
        entry_price=100.0,
        current_price=90.0,
        stop_loss_pct=15.0,
        take_profit_pct=20.0,
    )

    assert conservative.should_exit is True
    assert wider.should_exit is False


def test_return_pct_is_deterministic():
    result = BacktestExitPolicy().evaluate(
        entry_price=100.0,
        current_price=125.0,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
    )
    assert result.return_pct == 25.0