from dataclasses import dataclass

from python.advanced_backtest_contract import (
    ADVANCED_BACKTEST_CONTRACT_VERSION,
)
from python.advanced_backtest_models import AdvancedBacktestConfig
from python.backtest_metrics import (
    AdvancedBacktestMetrics,
    calculate_backtest_metrics,
)
from python.backtest_execution_adapter import BacktestExecutionAdapter
from python.backtest_portfolio import BacktestPortfolio
from python.backtest_position_sizing import FixedDollarPositionSizer
from python.backtest_strategy_adapter import HistoricalStrategyAdapter
from python.multi_token_chronological_replay import (
    MultiTokenChronologicalReplay,
)
from python.backtest_exit_policy import BacktestExitPolicy

ADVANCED_BACKTEST_ENGINE_VERSION = "advanced_backtest_engine_v1"


@dataclass(frozen=True)
class AdvancedBacktestSummary:
    observations_processed: int
    entry_attempts: int
    exit_attempts: int
    failed_executions: int
    closed_positions: int
    open_positions: int
    starting_balance_usd: float
    ending_cash_usd: float
    realized_pnl_usd: float
    ending_equity_usd: float


@dataclass(frozen=True)
class AdvancedBacktestResult:
    engine_version: str
    contract_version: str
    dataset_id: str
    config: AdvancedBacktestConfig
    summary: AdvancedBacktestSummary
    metrics: AdvancedBacktestMetrics


class AdvancedBacktestEngine:
    def __init__(
        self,
        *,
        strategy_adapter=None,
        execution_adapter=None,
        exit_policy=None,
        position_sizer=None,
        portfolio_risk_manager=None,
    ):
        self.strategy = strategy_adapter or HistoricalStrategyAdapter()
        self.execution = execution_adapter or BacktestExecutionAdapter()
        self.exit_policy = exit_policy or BacktestExitPolicy()
        self.position_sizer = position_sizer or FixedDollarPositionSizer()
        self.portfolio_risk_manager = portfolio_risk_manager

    @staticmethod
    def _seed(config: AdvancedBacktestConfig, index: int, side: str) -> int:
        return (
            config.simulation_seed
            + index * 2
            + (1 if side == "sell" else 0)
        )

    def run(
        self,
        *,
        dataset_id: str,
        rows,
        config: AdvancedBacktestConfig,
    ) -> AdvancedBacktestResult:
        if not isinstance(dataset_id, str) or not dataset_id:
            raise ValueError("dataset_id must be a non-empty string")

        replay = MultiTokenChronologicalReplay(rows)
        portfolio = BacktestPortfolio(config.starting_balance_usd)

        entry_attempts = 0
        exit_attempts = 0
        failed_executions = 0
        observations_processed = 0
        last_prices: dict[str, float] = {}

        for event in replay:
            observations_processed += 1
            row = event.row
            address = row["address"]
            price = float(row["price"])
            liquidity = float(row["liquidity_usd"])
            last_prices[address] = price

            if self.portfolio_risk_manager is not None:
                self.portfolio_risk_manager.observe_portfolio(
                    portfolio,
                    last_prices,
                )

            position = portfolio.positions.get(address)

            if position is not None:
                exit_decision = self.exit_policy.evaluate(
                    entry_price=position.entry_price,
                    current_price=price,
                    stop_loss_pct=config.stop_loss_pct,
                    take_profit_pct=config.take_profit_pct,
                )

                if exit_decision.should_exit:
                    exit_attempts += 1

                    execution = self.execution.execute(
                        side="sell",
                        market_price=price,
                        requested_usd=position.quantity * price,
                        liquidity_usd=liquidity,
                        simulation_seed=self._seed(config, event.index, "sell"),
                    )

                    if execution.success:
                        portfolio.apply_sell(
                            address=address,
                            execution=execution,
                        )
                    else:
                        failed_executions += 1
                        portfolio.apply_failed_execution(execution)

                # Never exit and re-enter from the same observation.
                continue

            if len(portfolio.positions) >= config.max_open_positions:
                continue

            signal = self.strategy.evaluate(
                row,
                score_threshold=config.score_threshold,
            )

            if not signal.passes_entry:
                continue

            size_decision = self.position_sizer.determine(
                available_cash_usd=portfolio.cash_usd,
                target_position_usd=config.position_size_usd,
            )

            requested_usd = size_decision.requested_usd

            if self.portfolio_risk_manager is not None:
                risk_decision = (
                    self.portfolio_risk_manager.evaluate_entry(
                        timestamp=row["timestamp"],
                        address=address,
                        portfolio=portfolio,
                        prices=last_prices,
                        proposed_entry_usd=requested_usd,
                        stop_loss_pct=config.stop_loss_pct,
                    )
                )

                requested_usd = (
                    risk_decision.approved_entry_usd
                )

            if requested_usd <= 0:
                continue

            entry_attempts += 1

            execution = self.execution.execute(
                side="buy",
                market_price=price,
                requested_usd=requested_usd,
                liquidity_usd=liquidity,
                simulation_seed=self._seed(config, event.index, "buy"),
            )

            if execution.success:
                portfolio.apply_buy(
                    address=address,
                    symbol=row["symbol"],
                    timestamp=row["timestamp"],
                    execution=execution,
                )
            else:
                failed_executions += 1
                portfolio.apply_failed_execution(execution)

        ending_equity = portfolio.equity_usd(last_prices)

        metrics = calculate_backtest_metrics(
            starting_balance_usd=config.starting_balance_usd,
            ending_equity_usd=ending_equity,
            closed_trade_pnls=portfolio.closed_trade_pnls,
            realized_pnl_usd=portfolio.realized_pnl_usd,
        )

        return AdvancedBacktestResult(
            engine_version=ADVANCED_BACKTEST_ENGINE_VERSION,
            contract_version=ADVANCED_BACKTEST_CONTRACT_VERSION,
            dataset_id=dataset_id,
            config=config,
            summary=AdvancedBacktestSummary(
                observations_processed=observations_processed,
                entry_attempts=entry_attempts,
                exit_attempts=exit_attempts,
                failed_executions=failed_executions,
                closed_positions=portfolio.closed_positions,
                open_positions=len(portfolio.positions),
                starting_balance_usd=config.starting_balance_usd,
                ending_cash_usd=portfolio.cash_usd,
                realized_pnl_usd=portfolio.realized_pnl_usd,
                ending_equity_usd=ending_equity,
            ),
            metrics=metrics,
        )
