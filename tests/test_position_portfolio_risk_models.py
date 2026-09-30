from dataclasses import FrozenInstanceError

import pytest

from python.position_portfolio_risk_models import (
    EntryPortfolioRiskDecision,
    PortfolioExposureCaps,
    PortfolioRiskSnapshot,
)


def snapshot():
    return PortfolioRiskSnapshot(
        cash_usd=800,
        equity_usd=1000,
        gross_exposure_usd=200,
        gross_exposure_pct_equity=20,
        cash_reserve_pct_equity=80,
        open_positions=1,
        peak_equity_usd=1000,
        drawdown_usd=0,
        drawdown_pct=0,
    )


def test_snapshot_is_immutable():
    value = snapshot()

    with pytest.raises(FrozenInstanceError):
        value.cash_usd = 1


def test_exposure_caps_model():
    caps = PortfolioExposureCaps(
        single_position_cap_usd=200,
        gross_remaining_cap_usd=400,
    )

    assert caps.single_position_cap_usd == 200


def test_entry_decision_is_immutable():
    decision = EntryPortfolioRiskDecision(
        timestamp="2026-01-01T00:00:00Z",
        address="token",
        proposed_entry_usd=100,
        approved_entry_usd=100,
        classification="ALLOW",
        reasons=(),
        snapshot=snapshot(),
    )

    with pytest.raises(FrozenInstanceError):
        decision.classification = "BLOCK"
