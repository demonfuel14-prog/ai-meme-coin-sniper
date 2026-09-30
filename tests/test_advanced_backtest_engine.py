from python.advanced_backtest_engine import AdvancedBacktestEngine
from python.advanced_backtest_models import AdvancedBacktestConfig
from python.backtest_execution_adapter import BacktestExecutionOutcome


def row(timestamp, price):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": price,
        "liquidity_usd": 50000.0,
        "volume_24h_usd": 60000.0,
        "buys_24h": 200,
        "sells_24h": 50,
    }


class DeterministicExecution:
    def execute(
        self,
        *,
        side,
        market_price,
        requested_usd,
        liquidity_usd,
        simulation_seed,
    ):
        fee = requested_usd * 0.003 + 0.01
        quantity = requested_usd / market_price

        return BacktestExecutionOutcome(
            simulation_seed=simulation_seed,
            success=True,
            side=side,
            requested_usd=requested_usd,
            filled_usd=requested_usd,
            market_price=market_price,
            execution_price=market_price,
            slippage_pct=0.0,
            trading_fee_usd=requested_usd * 0.003,
            network_fee_usd=0.01,
            latency_ms=100,
            latency_price_move_pct=0.0,
            delayed_market_price=market_price,
            token_amount=quantity,
            total_fees_usd=fee,
            cash_change_usd=(
                -(requested_usd + fee)
                if side == "buy"
                else requested_usd - fee
            ),
            partial_fill=False,
            failure_reason=None,
        )


def test_complete_entry_to_take_profit_replay():
    engine = AdvancedBacktestEngine(
        execution_adapter=DeterministicExecution(),
    )

    result = engine.run(
        dataset_id="dataset-test",
        rows=[
            row("2026-01-01T00:00:00Z", 1.00),
            row("2026-01-01T00:01:00Z", 1.10),
            row("2026-01-01T00:02:00Z", 1.25),
        ],
        config=AdvancedBacktestConfig(),
    )

    summary = result.summary

    assert summary.observations_processed == 3
    assert summary.entry_attempts == 1
    assert summary.exit_attempts == 1
    assert summary.failed_executions == 0
    assert summary.closed_positions == 1
    assert summary.open_positions == 0
    assert summary.realized_pnl_usd > 0
    assert summary.ending_equity_usd > summary.starting_balance_usd


def test_same_inputs_produce_same_result():
    engine = AdvancedBacktestEngine(
        execution_adapter=DeterministicExecution(),
    )

    kwargs = dict(
        dataset_id="dataset-test",
        rows=[
            row("2026-01-01T00:00:00Z", 1.00),
            row("2026-01-01T00:01:00Z", 1.25),
        ],
        config=AdvancedBacktestConfig(simulation_seed=100),
    )

    assert engine.run(**kwargs) == engine.run(**kwargs)


def test_future_observation_cannot_trigger_early_exit():
    engine = AdvancedBacktestEngine(
        execution_adapter=DeterministicExecution(),
    )

    result = engine.run(
        dataset_id="dataset-test",
        rows=[
            row("2026-01-01T00:00:00Z", 1.00),
            row("2026-01-01T00:01:00Z", 1.05),
            row("2026-01-01T00:02:00Z", 1.25),
        ],
        config=AdvancedBacktestConfig(),
    )

    assert result.summary.exit_attempts == 1


def test_default_engine_uses_real_execution_adapter():
    engine = AdvancedBacktestEngine()
    assert engine.execution.version == "backtest_execution_adapter_v1"