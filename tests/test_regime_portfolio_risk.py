from python.advanced_backtest_models import (
    AdvancedBacktestConfig,
)
from python.regime_portfolio_risk import (
    build_regime_portfolio_risk_evidence,
)


def row(timestamp, price):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": price,
        "liquidity_usd": 50000,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_regime_portfolio_evidence_is_deterministic():
    rows = [
        row("2026-01-01T00:00:00Z", 1.00),
        row("2026-01-01T00:01:00Z", 1.01),
        row("2026-01-01T00:02:00Z", 1.02),
    ]

    kwargs = dict(
        dataset_id="regime-portfolio-risk",
        backtest_config=AdvancedBacktestConfig(),
    )

    assert (
        build_regime_portfolio_risk_evidence(
            rows,
            **kwargs,
        )
        ==
        build_regime_portfolio_risk_evidence(
            rows,
            **kwargs,
        )
    )


def test_decision_totals_are_nonnegative():
    rows = [
        row("2026-01-01T00:00:00Z", 1.00),
        row("2026-01-01T00:01:00Z", 1.01),
    ]

    result = build_regime_portfolio_risk_evidence(
        rows,
        dataset_id="regime-portfolio-risk",
        backtest_config=AdvancedBacktestConfig(),
    )

    assert all(
        item.decisions >= 0
        and item.approved_entry_usd >= 0
        and item.proposed_entry_usd >= 0
        for item in result
    )
