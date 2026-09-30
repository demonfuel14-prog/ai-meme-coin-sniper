from python.backtest_execution_adapter import BacktestExecutionOutcome
from python.backtest_position import (
    BacktestPosition,
    PositionExitResult,
    apply_sell,
    open_position,
)

BACKTEST_PORTFOLIO_VERSION = "backtest_portfolio_v1"


class BacktestPortfolio:
    def __init__(self, starting_cash_usd: float):
        if starting_cash_usd <= 0:
            raise ValueError("starting cash must be positive")

        self.starting_cash_usd = float(starting_cash_usd)
        self.cash_usd = float(starting_cash_usd)
        self.positions: dict[str, BacktestPosition] = {}
        self.realized_pnl_usd = 0.0
        self.closed_positions = 0
        self.closed_trade_pnls: list[float] = []

    def apply_failed_execution(self, execution: BacktestExecutionOutcome) -> None:
        if execution.success:
            raise ValueError("execution is not failed")

        self.cash_usd += execution.cash_change_usd

        if self.cash_usd < -1e-9:
            raise ValueError("failed execution caused negative cash")

    def apply_buy(
        self,
        *,
        address: str,
        symbol: str,
        timestamp: str,
        execution: BacktestExecutionOutcome,
    ) -> BacktestPosition:
        if address in self.positions:
            raise ValueError("position already open")

        cost = -execution.cash_change_usd

        if not execution.success or cost <= 0:
            raise ValueError("successful funded buy required")

        if cost > self.cash_usd:
            raise ValueError("insufficient backtest cash")

        position = open_position(
            address=address,
            symbol=symbol,
            timestamp=timestamp,
            execution=execution,
        )

        self.cash_usd -= cost
        self.positions[address] = position
        return position

    def apply_sell(
        self,
        *,
        address: str,
        execution: BacktestExecutionOutcome,
    ) -> PositionExitResult:
        if address not in self.positions:
            raise ValueError("position is not open")

        result = apply_sell(
            self.positions[address],
            execution,
        )

        self.cash_usd += result.net_proceeds_usd
        self.realized_pnl_usd += result.realized_pnl_delta_usd

        if result.closed:
            self.closed_trade_pnls.append(
                result.position.realized_pnl_usd
            )
            del self.positions[address]
            self.closed_positions += 1
        else:
            self.positions[address] = result.position

        return result

    def equity_usd(self, prices: dict[str, float]) -> float:
        value = self.cash_usd

        for address, position in self.positions.items():
            if address not in prices:
                raise ValueError(f"missing mark price for {address}")
            value += position.quantity * prices[address]

        return value