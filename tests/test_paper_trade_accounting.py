from types import SimpleNamespace

import pytest

import python.paper_trading as paper


def test_complete_buy_hold_sell_accounting(
    tmp_path,
    monkeypatch,
):
    history_path = tmp_path / "paper_history.json"

    quantity = 100.0 / 1.02

    buy_execution = SimpleNamespace(
        execution_id="buy-test-1",
        success=True,
        execution_price=1.02,
        token_amount=quantity,
        filled_usd=100.0,
        trading_fee_usd=0.30,
        network_fee_usd=0.01,
        total_fees_usd=0.31,
        cash_change_usd=-100.31,
        slippage_pct=0.02,
        latency_ms=500,
        partial_fill=False,
        failure_reason=None,
    )

    sell_price = 1.20
    gross_sale_proceeds = quantity * sell_price
    sell_trading_fee = (
        gross_sale_proceeds * 0.003
    )
    sell_total_fees = sell_trading_fee + 0.01
    sell_net_proceeds = (
        gross_sale_proceeds - sell_total_fees
    )

    sell_execution = SimpleNamespace(
        execution_id="sell-test-1",
        success=True,
        execution_price=sell_price,
        token_amount=quantity,
        filled_usd=gross_sale_proceeds,
        trading_fee_usd=sell_trading_fee,
        network_fee_usd=0.01,
        total_fees_usd=sell_total_fees,
        cash_change_usd=sell_net_proceeds,
        slippage_pct=0.02,
        latency_ms=600,
        partial_fill=False,
        failure_reason=None,
    )

    execution_calls = []

    def fake_simulate_execution(**kwargs):
        execution_calls.append(kwargs)

        if kwargs["side"] == "buy":
            return buy_execution

        if kwargs["side"] == "sell":
            return sell_execution

        raise AssertionError(
            f"Unexpected side: {kwargs['side']}"
        )

    monkeypatch.setattr(
        paper,
        "simulate_execution",
        fake_simulate_execution,
    )

    trader = paper.PaperTrader(
        history_path=history_path,
        starting_balance=1000.0,
        position_size_usd=100.0,
        stop_loss_pct=10.0,
        take_profit_pct=20.0,
        strategy_version="accounting_test",
    )

    # -------------------------
    # BUY
    # -------------------------

    trader.process_scan(
        [
            {
                "address": "TEST_TOKEN",
                "symbol": "TEST",
                "score": 100,
                "price": 1.0,
                "liquidity": 10000.0,
            }
        ],
        score_threshold=65,
    )

    assert len(trader.state["open_positions"]) == 1
    assert len(trader.state["closed_trades"]) == 0

    position = trader.state["open_positions"][0]

    assert position["entry_price"] == pytest.approx(
        1.02
    )

    assert position["quantity"] == pytest.approx(
        quantity
    )

    assert position["invested_usd"] == pytest.approx(
        100.31
    )

    assert position["entry_fees_usd"] == pytest.approx(
        0.31
    )

    assert position["entry_slippage_pct"] == pytest.approx(
        0.02
    )

    assert trader.state[
        "virtual_balance"
    ] == pytest.approx(899.69)

    # -------------------------
    # HOLD
    # -------------------------

    trader.process_scan(
        [
            {
                "address": "TEST_TOKEN",
                "symbol": "TEST",
                "score": 100,
                "price": 1.10,
                "liquidity": 10000.0,
            }
        ],
        score_threshold=65,
        allow_new_entries=False,
    )

    assert len(trader.state["open_positions"]) == 1
    assert len(trader.state["closed_trades"]) == 0

    held_position = trader.state[
        "open_positions"
    ][0]

    assert held_position[
        "current_price"
    ] == pytest.approx(1.10)

    assert len(execution_calls) == 1

    # -------------------------
    # SELL
    # -------------------------

    trader.process_scan(
        [
            {
                "address": "TEST_TOKEN",
                "symbol": "TEST",
                "score": 100,
                "price": 2.0,
                "liquidity": 10000.0,
            }
        ],
        score_threshold=65,
        allow_new_entries=False,
    )

    assert len(trader.state["open_positions"]) == 0
    assert len(trader.state["closed_trades"]) == 1
    assert len(execution_calls) == 2

    closed = trader.state["closed_trades"][0]

    expected_realized_pnl = (
        sell_net_proceeds - 100.31
    )

    expected_final_balance = (
        1000.0 + expected_realized_pnl
    )

    assert closed["entry_fees_usd"] == pytest.approx(
        0.31
    )

    assert closed["exit_fees_usd"] == pytest.approx(
        sell_total_fees
    )

    assert closed[
        "exit_value_usd"
    ] == pytest.approx(sell_net_proceeds)

    assert closed[
        "realized_pnl_usd"
    ] == pytest.approx(expected_realized_pnl)

    assert trader.state[
        "virtual_balance"
    ] == pytest.approx(expected_final_balance)

    summary = trader.summary()

    assert summary["open_value"] == pytest.approx(
        0.0
    )

    assert summary["realized_pnl"] == pytest.approx(
        expected_realized_pnl
    )

    assert summary["total_pnl"] == pytest.approx(
        expected_realized_pnl
    )

    assert (
        summary["virtual_balance"]
        - summary["starting_balance"]
    ) == pytest.approx(expected_realized_pnl)

    # Confirm the isolated history persisted.
    reloaded = paper.PaperTrader(
        history_path=history_path,
        starting_balance=1000.0,
    )

    assert len(
        reloaded.state["open_positions"]
    ) == 0

    assert len(
        reloaded.state["closed_trades"]
    ) == 1

    assert reloaded.state[
        "virtual_balance"
    ] == pytest.approx(expected_final_balance)