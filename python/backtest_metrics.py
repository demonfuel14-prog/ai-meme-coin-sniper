from dataclasses import dataclass
import math

BACKTEST_METRICS_VERSION = "advanced_backtest_metrics_v1"


@dataclass(frozen=True)
class AdvancedBacktestMetrics:
    total_return_pct: float
    realized_pnl_usd: float
    trade_count: int
    winning_trades: int
    losing_trades: int
    win_rate_pct: float
    gross_profit_usd: float
    gross_loss_usd: float
    profit_factor: float | None
    expectancy_usd: float
    max_closed_trade_drawdown_usd: float
    max_closed_trade_drawdown_pct: float
    closed_trade_equity_curve: tuple[float, ...]


def calculate_backtest_metrics(
    *,
    starting_balance_usd: float,
    ending_equity_usd: float,
    closed_trade_pnls,
    realized_pnl_usd=None,
) -> AdvancedBacktestMetrics:
    if starting_balance_usd <= 0:
        raise ValueError("starting balance must be positive")

    pnls = tuple(float(value) for value in closed_trade_pnls)

    if any(not math.isfinite(value) for value in pnls):
        raise ValueError("trade P/L must be finite")

    if realized_pnl_usd is None:
        realized_pnl = sum(pnls)
    else:
        realized_pnl = float(realized_pnl_usd)

    if not math.isfinite(realized_pnl):
        raise ValueError("realized P/L must be finite")

    wins = tuple(value for value in pnls if value > 0)
    losses = tuple(value for value in pnls if value < 0)

    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))

    if gross_loss > 0:
        profit_factor = gross_profit / gross_loss
    else:
        profit_factor = None

    equity = [float(starting_balance_usd)]
    running = float(starting_balance_usd)

    peak = running
    max_drawdown = 0.0
    max_drawdown_pct = 0.0

    for pnl in pnls:
        running += pnl
        equity.append(running)

        peak = max(peak, running)
        drawdown = peak - running

        if drawdown > max_drawdown:
            max_drawdown = drawdown

        if peak > 0:
            drawdown_pct = drawdown / peak * 100.0
            max_drawdown_pct = max(
                max_drawdown_pct,
                drawdown_pct,
            )

    count = len(pnls)

    return AdvancedBacktestMetrics(
        total_return_pct=(
            (ending_equity_usd - starting_balance_usd)
            / starting_balance_usd
            * 100.0
        ),
        realized_pnl_usd=realized_pnl,
        trade_count=count,
        winning_trades=len(wins),
        losing_trades=len(losses),
        win_rate_pct=(
            len(wins) / count * 100.0
            if count
            else 0.0
        ),
        gross_profit_usd=gross_profit,
        gross_loss_usd=gross_loss,
        profit_factor=profit_factor,
        expectancy_usd=(
            sum(pnls) / count
            if count
            else 0.0
        ),
        max_closed_trade_drawdown_usd=max_drawdown,
        max_closed_trade_drawdown_pct=max_drawdown_pct,
        closed_trade_equity_curve=tuple(equity),
    )
