from dataclasses import dataclass

POSITION_PORTFOLIO_RISK_MODEL_VERSION = (
    "position_portfolio_risk_model_v1"
)


@dataclass(frozen=True)
class PortfolioRiskSnapshot:
    cash_usd: float
    equity_usd: float
    gross_exposure_usd: float
    gross_exposure_pct_equity: float
    cash_reserve_pct_equity: float
    open_positions: int
    peak_equity_usd: float
    drawdown_usd: float
    drawdown_pct: float


@dataclass(frozen=True)
class PortfolioExposureCaps:
    single_position_cap_usd: float
    gross_remaining_cap_usd: float


@dataclass(frozen=True)
class EntryPortfolioRiskDecision:
    timestamp: str
    address: str
    proposed_entry_usd: float
    approved_entry_usd: float
    classification: str
    reasons: tuple[str, ...]
    snapshot: PortfolioRiskSnapshot
