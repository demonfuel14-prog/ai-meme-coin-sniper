from dataclasses import dataclass

from python.strategy import exit_reason

BACKTEST_EXIT_POLICY_VERSION = "backtest_exit_policy_v1"


@dataclass(frozen=True)
class BacktestExitDecision:
    reason: str | None
    entry_price: float
    current_price: float
    return_pct: float
    stop_loss_pct: float
    take_profit_pct: float

    @property
    def should_exit(self) -> bool:
        return self.reason is not None


class BacktestExitPolicy:
    version = BACKTEST_EXIT_POLICY_VERSION

    def evaluate(
        self,
        *,
        entry_price: float,
        current_price: float,
        stop_loss_pct: float,
        take_profit_pct: float,
    ) -> BacktestExitDecision:
        if entry_price <= 0 or current_price <= 0:
            raise ValueError("prices must be greater than zero")

        if stop_loss_pct <= 0 or take_profit_pct <= 0:
            raise ValueError("exit percentages must be greater than zero")

        reason = exit_reason(
            entry_price,
            current_price,
            stop_loss_pct,
            take_profit_pct,
        )

        return BacktestExitDecision(
            reason=reason,
            entry_price=entry_price,
            current_price=current_price,
            return_pct=(
                (current_price - entry_price)
                / entry_price
                * 100.0
            ),
            stop_loss_pct=stop_loss_pct,
            take_profit_pct=take_profit_pct,
        )