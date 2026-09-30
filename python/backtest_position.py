from dataclasses import dataclass, replace

from python.backtest_execution_adapter import BacktestExecutionOutcome

BACKTEST_POSITION_VERSION = "backtest_position_v1"
EPSILON = 1e-12


@dataclass(frozen=True)
class BacktestPosition:
    address: str
    symbol: str
    entry_timestamp: str
    entry_price: float
    initial_quantity: float
    quantity: float
    initial_cost_basis_usd: float
    remaining_cost_basis_usd: float
    realized_pnl_usd: float = 0.0


@dataclass(frozen=True)
class PositionExitResult:
    position: BacktestPosition
    sold_quantity: float
    gross_proceeds_usd: float
    allocated_fees_usd: float
    net_proceeds_usd: float
    released_cost_basis_usd: float
    realized_pnl_delta_usd: float
    closed: bool


def open_position(
    *,
    address: str,
    symbol: str,
    timestamp: str,
    execution: BacktestExecutionOutcome,
) -> BacktestPosition:
    if not execution.success or execution.side != "buy":
        raise ValueError("successful buy execution required")
    if execution.execution_price is None or execution.token_amount <= 0:
        raise ValueError("buy execution has no filled position")

    cost = -execution.cash_change_usd
    if cost <= 0:
        raise ValueError("buy cost basis must be positive")

    return BacktestPosition(
        address=address,
        symbol=symbol,
        entry_timestamp=timestamp,
        entry_price=execution.execution_price,
        initial_quantity=execution.token_amount,
        quantity=execution.token_amount,
        initial_cost_basis_usd=cost,
        remaining_cost_basis_usd=cost,
    )


def apply_sell(
    position: BacktestPosition,
    execution: BacktestExecutionOutcome,
) -> PositionExitResult:
    if not execution.success or execution.side != "sell":
        raise ValueError("successful sell execution required")
    if execution.execution_price is None or execution.token_amount <= 0:
        raise ValueError("sell execution has no fill")

    sold = min(execution.token_amount, position.quantity)
    fill_fraction = sold / execution.token_amount

    gross = sold * execution.execution_price
    fees = execution.total_fees_usd * fill_fraction
    net = gross - fees

    quantity_fraction = sold / position.quantity
    released_basis = position.remaining_cost_basis_usd * quantity_fraction
    realized_delta = net - released_basis

    remaining_quantity = max(position.quantity - sold, 0.0)
    remaining_basis = max(
        position.remaining_cost_basis_usd - released_basis,
        0.0,
    )

    if remaining_quantity <= EPSILON:
        remaining_quantity = 0.0
        remaining_basis = 0.0

    updated = replace(
        position,
        quantity=remaining_quantity,
        remaining_cost_basis_usd=remaining_basis,
        realized_pnl_usd=position.realized_pnl_usd + realized_delta,
    )

    return PositionExitResult(
        position=updated,
        sold_quantity=sold,
        gross_proceeds_usd=gross,
        allocated_fees_usd=fees,
        net_proceeds_usd=net,
        released_cost_basis_usd=released_basis,
        realized_pnl_delta_usd=realized_delta,
        closed=remaining_quantity == 0.0,
    )