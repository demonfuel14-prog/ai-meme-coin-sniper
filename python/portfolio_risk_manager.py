import math

from python.position_loss_budget import (
    calculate_loss_budget_cap,
)
from python.position_portfolio_risk_config import (
    PositionPortfolioRiskConfig,
)
from python.position_portfolio_risk_models import (
    EntryPortfolioRiskDecision,
)
from python.portfolio_cash_reserve_risk import (
    calculate_cash_reserve_cap,
)
from python.portfolio_drawdown_guard import (
    PortfolioDrawdownGuard,
)
from python.portfolio_exposure_risk import (
    calculate_exposure_caps,
)
from python.portfolio_risk_snapshot import (
    build_portfolio_risk_snapshot,
)

PORTFOLIO_RISK_MANAGER_VERSION = (
    "portfolio_risk_manager_v1"
)


class PortfolioRiskManager:
    version = PORTFOLIO_RISK_MANAGER_VERSION

    def __init__(self, config=None):
        self.config = (
            config
            or PositionPortfolioRiskConfig()
        )

        self.drawdown_guard = PortfolioDrawdownGuard(
            self.config
        )

        self.snapshots = []
        self.decisions = []

    def observe_portfolio(
        self,
        portfolio,
        prices,
    ):
        before = build_portfolio_risk_snapshot(
            portfolio,
            prices,
            peak_equity_usd=(
                self.drawdown_guard.peak_equity_usd
            ),
        )

        self.drawdown_guard.observe(
            before.equity_usd
        )

        snapshot = build_portfolio_risk_snapshot(
            portfolio,
            prices,
            peak_equity_usd=(
                self.drawdown_guard.peak_equity_usd
            ),
        )

        self.snapshots.append(snapshot)
        return snapshot

    def evaluate_entry(
        self,
        *,
        timestamp,
        address,
        portfolio,
        prices,
        proposed_entry_usd,
        stop_loss_pct,
    ):
        proposed = float(proposed_entry_usd)

        if (
            not math.isfinite(proposed)
            or proposed < 0
        ):
            raise ValueError(
                "proposed entry must be finite and nonnegative"
            )

        snapshot = build_portfolio_risk_snapshot(
            portfolio,
            prices,
            peak_equity_usd=(
                self.drawdown_guard.peak_equity_usd
            ),
        )

        if self.drawdown_guard.is_blocked(
            snapshot.equity_usd
        ):
            decision = EntryPortfolioRiskDecision(
                timestamp=timestamp,
                address=address,
                proposed_entry_usd=proposed,
                approved_entry_usd=0.0,
                classification="BLOCK",
                reasons=("MAX_PORTFOLIO_DRAWDOWN",),
                snapshot=snapshot,
            )

            self.decisions.append(decision)
            return decision

        exposure = calculate_exposure_caps(
            snapshot,
            self.config,
        )

        cash_cap = calculate_cash_reserve_cap(
            snapshot,
            self.config,
        )

        loss_cap = calculate_loss_budget_cap(
            equity_usd=snapshot.equity_usd,
            stop_loss_pct=stop_loss_pct,
            config=self.config,
        )

        caps = {
            "SINGLE_POSITION_CONCENTRATION": (
                exposure.single_position_cap_usd
            ),
            "GROSS_PORTFOLIO_EXPOSURE": (
                exposure.gross_remaining_cap_usd
            ),
            "MINIMUM_CASH_RESERVE": cash_cap,
            "STOP_LOSS_LOSS_BUDGET": loss_cap,
        }

        approved = max(
            0.0,
            min(
                [proposed]
                + list(caps.values())
            ),
        )

        reasons = tuple(
            name
            for name, cap in caps.items()
            if cap + 1e-9 < proposed
        )

        if approved <= 0:
            classification = "BLOCK"
        elif approved + 1e-9 < proposed:
            classification = "CAP"
        else:
            classification = "ALLOW"

        decision = EntryPortfolioRiskDecision(
            timestamp=timestamp,
            address=address,
            proposed_entry_usd=proposed,
            approved_entry_usd=approved,
            classification=classification,
            reasons=reasons,
            snapshot=snapshot,
        )

        self.decisions.append(decision)
        return decision
