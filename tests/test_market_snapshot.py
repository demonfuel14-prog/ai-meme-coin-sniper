from types import SimpleNamespace

import python.paper_trading as paper
from python.learning_dataset import build_learning_row


def _fake_execution(
    *,
    side,
    market_price,
    requested_usd,
    liquidity_usd=None,
    log_execution=False,
):
    trading_fee = requested_usd * 0.003
    network_fee = 0.01
    total_fees = trading_fee + network_fee
    token_amount = requested_usd / market_price

    if side == "buy":
        cash_change = -(requested_usd + total_fees)
        execution_id = "test-buy"
    else:
        cash_change = requested_usd - total_fees
        execution_id = "test-sell"

    return SimpleNamespace(
        success=True,
        execution_id=execution_id,
        execution_price=market_price,
        filled_usd=requested_usd,
        token_amount=token_amount,
        total_fees_usd=total_fees,
        trading_fee_usd=trading_fee,
        network_fee_usd=network_fee,
        cash_change_usd=cash_change,
        slippage_pct=0.0,
        latency_ms=100,
        partial_fill=False,
        failure_reason=None,
    )


def test_market_snapshot_survives_trade_lifecycle(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        paper,
        "simulate_execution",
        _fake_execution,
    )

    trader = paper.PaperTrader(
        tmp_path / "paper_history.json",
        starting_balance=1_000.0,
        position_size_usd=100.0,
        stop_loss_pct=10.0,
        take_profit_pct=20.0,
        strategy_version="strategy_test",
        enforce_daily_limits=False,
    )

    entry_token = {
        "address": "token-address",
        "symbol": "TEST",
        "price": 0.001,
        "liquidity": 50_000.0,
        "volume_24h": 250_000.0,
        "buys": 1_200,
        "sells": 800,
        "transactions": 2_000,
        "score": 80,
    }

    trader.process_scan(
        [entry_token],
        score_threshold=65,
    )

    assert len(trader.state["open_positions"]) == 1

    position = trader.state["open_positions"][0]

    assert position["liquidity_at_entry"] == 50_000.0
    assert position["volume_24h_at_entry"] == 250_000.0
    assert position["buys_at_entry"] == 1_200.0
    assert position["sells_at_entry"] == 800.0
    assert position["transactions_at_entry"] == 2_000.0
    assert position["buy_sell_ratio_at_entry"] == 1.5
    assert position["momentum_at_entry"] is None
    assert position["token_age_at_entry"] is None

    exit_token = {
        **entry_token,
        "price": 0.002,
        "score": 0,
        "volume_24h": 999_999.0,
        "buys": 1,
        "sells": 999,
        "transactions": 1_000,
    }

    trader.process_scan(
        [exit_token],
        score_threshold=65,
    )

    assert len(trader.state["closed_trades"]) == 1

    closed_trade = trader.state["closed_trades"][0]

    # Entry snapshot must not be replaced by exit conditions.
    assert closed_trade["volume_24h_at_entry"] == 250_000.0
    assert closed_trade["buys_at_entry"] == 1_200.0
    assert closed_trade["sells_at_entry"] == 800.0
    assert closed_trade["transactions_at_entry"] == 2_000.0
    assert closed_trade["buy_sell_ratio_at_entry"] == 1.5

    learning_row = build_learning_row(closed_trade)

    assert (
        learning_row["features"]["volume_24h_at_entry"]
        == 250_000.0
    )
    assert (
        learning_row["features"]["buys_at_entry"]
        == 1_200.0
    )
    assert (
        learning_row["features"]["sells_at_entry"]
        == 800.0
    )
    assert (
        learning_row["features"]["transactions_at_entry"]
        == 2_000.0
    )
    assert (
        learning_row["features"]["buy_sell_ratio_at_entry"]
        == 1.5
    )
    assert (
        learning_row["feature_availability"][
            "volume_24h_at_entry"
        ]
        is True
    )
