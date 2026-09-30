from types import SimpleNamespace

from python.regime_transition_analysis import (
    analyze_observation_transitions,
    analyze_trade_transitions,
)


def snapshot(address, regime):
    return SimpleNamespace(
        address=address,
        composite_regime=regime,
    )


def trade(entry, exit_, pnl):
    return SimpleNamespace(
        entry_regime=entry,
        exit_regime=exit_,
        realized_pnl_usd=pnl,
    )


def test_observation_transitions_are_token_local():
    result = analyze_observation_transitions([
        snapshot("a", "R1"),
        snapshot("b", "X1"),
        snapshot("a", "R2"),
        snapshot("b", "X2"),
    ])

    pairs = {
        (item.from_regime, item.to_regime)
        for item in result
    }

    assert pairs == {
        ("R1", "R2"),
        ("X1", "X2"),
    }


def test_trade_transition_pnl_is_aggregated():
    result = analyze_trade_transitions([
        trade("A", "B", 10),
        trade("A", "B", -2),
    ])[0]

    assert result.trade_count == 2
    assert result.realized_pnl_usd == 8
