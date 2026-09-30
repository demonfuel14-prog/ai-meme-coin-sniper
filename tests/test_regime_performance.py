from types import SimpleNamespace
import pytest

from python.regime_performance import calculate_regime_performance


def trade(regime, pnl, pct):
    return SimpleNamespace(
        entry_regime=regime,
        realized_pnl_usd=pnl,
        realized_pnl_pct=pct,
    )


def test_metrics_are_grouped_by_entry_regime():
    result = calculate_regime_performance([
        trade("A", 10, 10),
        trade("A", -5, -5),
        trade("B", 20, 20),
    ])

    assert [item.regime for item in result] == ["A", "B"]

    a = result[0]

    assert a.trade_count == 2
    assert a.wins == 1
    assert a.losses == 1
    assert a.win_rate_pct == 50
    assert a.realized_pnl_usd == 5
    assert a.profit_factor == 2


def test_no_loss_does_not_invent_profit_factor():
    result = calculate_regime_performance([
        trade("A", 10, 10),
    ])[0]

    assert result.profit_factor is None
