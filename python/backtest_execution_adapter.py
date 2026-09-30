from dataclasses import dataclass

from python.execution_simulator import simulate_execution

BACKTEST_EXECUTION_ADAPTER_VERSION = "backtest_execution_adapter_v1"


@dataclass(frozen=True)
class BacktestExecutionOutcome:
    simulation_seed: int
    success: bool
    side: str
    requested_usd: float
    filled_usd: float
    market_price: float
    execution_price: float | None
    slippage_pct: float
    trading_fee_usd: float
    network_fee_usd: float
    latency_ms: int
    latency_price_move_pct: float
    delayed_market_price: float | None
    token_amount: float
    total_fees_usd: float
    cash_change_usd: float
    partial_fill: bool
    failure_reason: str | None


class BacktestExecutionAdapter:
    version = BACKTEST_EXECUTION_ADAPTER_VERSION

    def execute(
        self,
        *,
        side: str,
        market_price: float,
        requested_usd: float,
        liquidity_usd: float | None,
        simulation_seed: int,
    ) -> BacktestExecutionOutcome:
        execution = simulate_execution(
            side=side,
            market_price=market_price,
            requested_usd=requested_usd,
            liquidity_usd=liquidity_usd,
            simulation_seed=simulation_seed,
            log_execution=False,
        )

        return BacktestExecutionOutcome(
            simulation_seed=simulation_seed,
            success=execution.success,
            side=execution.side,
            requested_usd=execution.requested_usd,
            filled_usd=execution.filled_usd,
            market_price=execution.market_price,
            execution_price=execution.execution_price,
            slippage_pct=execution.slippage_pct,
            trading_fee_usd=execution.trading_fee_usd,
            network_fee_usd=execution.network_fee_usd,
            latency_ms=execution.latency_ms,
            latency_price_move_pct=execution.latency_price_move_pct,
            delayed_market_price=execution.delayed_market_price,
            token_amount=execution.token_amount,
            total_fees_usd=execution.total_fees_usd,
            cash_change_usd=execution.cash_change_usd,
            partial_fill=execution.partial_fill,
            failure_reason=execution.failure_reason,
        )