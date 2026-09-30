from dataclasses import dataclass

REGIME_PERFORMANCE_VERSION = "regime_performance_v1"


@dataclass(frozen=True)
class RegimePerformanceMetrics:
    regime: str
    trade_count: int
    wins: int
    losses: int
    win_rate_pct: float
    realized_pnl_usd: float
    average_pnl_usd: float
    average_return_pct: float
    gross_profit_usd: float
    gross_loss_usd: float
    profit_factor: float | None
    max_closed_trade_drawdown_usd: float


def calculate_regime_performance(trades):
    groups = {}

    for trade in trades:
        groups.setdefault(
            trade.entry_regime,
            [],
        ).append(trade)

    output = []

    for regime in sorted(groups):
        records = groups[regime]
        pnls = [
            float(record.realized_pnl_usd)
            for record in records
        ]
        returns = [
            float(record.realized_pnl_pct)
            for record in records
        ]

        wins = [value for value in pnls if value > 0]
        losses = [value for value in pnls if value < 0]

        gross_profit = sum(wins)
        gross_loss = abs(sum(losses))

        running = 0.0
        peak = 0.0
        drawdown = 0.0

        for pnl in pnls:
            running += pnl
            peak = max(peak, running)
            drawdown = max(
                drawdown,
                peak - running,
            )

        count = len(records)

        output.append(
            RegimePerformanceMetrics(
                regime=regime,
                trade_count=count,
                wins=len(wins),
                losses=len(losses),
                win_rate_pct=(
                    len(wins) / count * 100.0
                    if count
                    else 0.0
                ),
                realized_pnl_usd=sum(pnls),
                average_pnl_usd=(
                    sum(pnls) / count
                    if count
                    else 0.0
                ),
                average_return_pct=(
                    sum(returns) / count
                    if count
                    else 0.0
                ),
                gross_profit_usd=gross_profit,
                gross_loss_usd=gross_loss,
                profit_factor=(
                    gross_profit / gross_loss
                    if gross_loss > 0
                    else None
                ),
                max_closed_trade_drawdown_usd=drawdown,
            )
        )

    return tuple(output)
