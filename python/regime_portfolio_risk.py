from dataclasses import dataclass

from python.market_regime_classifier import (
    MarketRegimeClassifier,
)
from python.risk_managed_backtest import (
    RiskManagedBacktestRunner,
)

REGIME_PORTFOLIO_RISK_VERSION = (
    "regime_portfolio_risk_v1"
)


@dataclass(frozen=True)
class RegimePortfolioRiskCell:
    regime: str
    risk_classification: str
    decisions: int
    approved_entry_usd: float
    proposed_entry_usd: float


def build_regime_portfolio_risk_evidence(
    rows,
    *,
    dataset_id,
    backtest_config,
    portfolio_risk_config=None,
    token_risk_config=None,
    regime_config=None,
):
    rows = tuple(
        dict(row)
        for row in rows
    )

    regimes = MarketRegimeClassifier(
        regime_config
    ).classify(rows)

    regime_map = {
        (item.address, item.timestamp): (
            item.composite_regime
        )
        for item in regimes
    }

    evidence = RiskManagedBacktestRunner().run(
        dataset_id=dataset_id,
        rows=rows,
        config=backtest_config,
        token_risk_config=token_risk_config,
        portfolio_risk_config=portfolio_risk_config,
    )

    groups = {}

    for decision in (
        evidence.portfolio_risk_decisions
    ):
        key = (
            decision.address,
            decision.timestamp,
        )

        regime = regime_map.get(
            key,
            "UNCLASSIFIED",
        )

        group_key = (
            regime,
            decision.classification,
        )

        bucket = groups.setdefault(
            group_key,
            {
                "decisions": 0,
                "approved": 0.0,
                "proposed": 0.0,
            },
        )

        bucket["decisions"] += 1
        bucket["approved"] += (
            decision.approved_entry_usd
        )
        bucket["proposed"] += (
            decision.proposed_entry_usd
        )

    return tuple(
        RegimePortfolioRiskCell(
            regime=key[0],
            risk_classification=key[1],
            decisions=value["decisions"],
            approved_entry_usd=value["approved"],
            proposed_entry_usd=value["proposed"],
        )
        for key, value in sorted(
            groups.items()
        )
    )
