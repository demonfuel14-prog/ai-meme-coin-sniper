from dataclasses import replace
import pytest

from python.foundry_counterfactual_execution import (
    COUNTERFACTUAL_EXECUTION_VERSION,
    SUPPORTED_EXIT_ARCHITECTURES,
    ExecutionAssumptions,
    ExitPlan,
    MarketBar,
    aggregate_correlated_outcomes,
    assumptions_fingerprint,
    compare_exit_architectures,
    execution_contract,
    path_fingerprint,
    replay_counterfactual,
    validate_market_path,
)

def bars(prices, liquidities=None, momenta=None):
    liquidities = liquidities or [100000.0] * len(prices)
    momenta = momenta or [None] * len(prices)
    return [
        MarketBar(
            timestamp=f"2026-10-01T10:{i:02d}:00+00:00",
            price=float(price),
            liquidity_usd=float(liquidities[i]),
            momentum=momenta[i],
        )
        for i, price in enumerate(prices)
    ]

def replay(architecture, prices, **kwargs):
    return replay_counterfactual(
        opportunity_id="opp_one",
        correlation_group_id="corr_one",
        evaluation_id="eval_one",
        strategy_id="strategy_one",
        ruleset_fingerprint="rules_one",
        decision="ENTER",
        position_size_usd=100.0,
        path=bars(prices),
        exit_plan=ExitPlan(architecture=architecture, **kwargs),
    )

def test_contract_version_and_all_ten_exit_architectures():
    contract = execution_contract()
    assert contract["version"] == COUNTERFACTUAL_EXECUTION_VERSION
    assert len(SUPPORTED_EXIT_ARCHITECTURES) == 10
    assert set(contract["supported_exit_architectures"]) == set(SUPPORTED_EXIT_ARCHITECTURES)

def test_counterfactuals_never_become_independent_samples():
    contract = execution_contract()
    assert contract["counterfactual_outcomes_are_independent_samples"] is False
    assert contract["same_opportunity_across_exit_variants"] is True

def test_production_authority_is_zero():
    contract = execution_contract()
    for key in (
        "automatic_production_promotion",
        "champion_mutation",
        "paper_history_mutation",
        "wallet_authority",
        "real_money_execution",
    ):
        assert contract[key] is False

def test_execution_costs_are_mandatory():
    contract = execution_contract()
    assert contract["fees_required"] is True
    assert contract["slippage_required"] is True
    assert contract["liquidity_capacity_required"] is True
    assert contract["partial_fills_modeled"] is True
    assert contract["latency_required"] is True

def test_market_path_requires_timezone_and_strict_order():
    with pytest.raises(ValueError):
        MarketBar("2026-10-01T10:00:00", 1.0, 10000.0)
    duplicate = [
        MarketBar("2026-10-01T10:00:00+00:00", 1.0, 10000.0),
        MarketBar("2026-10-01T10:00:00+00:00", 1.1, 10000.0),
    ]
    with pytest.raises(ValueError):
        validate_market_path(duplicate)

def test_path_and_assumption_fingerprints_are_deterministic():
    path = bars([1.0, 1.1, 1.05])
    assert path_fingerprint(path) == path_fingerprint(path)
    a = ExecutionAssumptions()
    assert assumptions_fingerprint(a) == assumptions_fingerprint(a)

def test_fixed_take_profit_replay():
    out = replay("fixed_tp_sl", [1.0, 1.05, 1.21, 1.20])
    assert out.status == "closed"
    assert out.exit_reason == "take_profit"
    assert out.bars_held == 2
    assert out.counterfactual is True
    assert out.independent_market_observation is False

def test_fixed_stop_loss_replay():
    out = replay("fixed_tp_sl", [1.0, 0.95, 0.89, 0.88])
    assert out.exit_reason == "stop_loss"
    assert out.realized_pnl_usd < 0

def test_trailing_profit_activates_then_retraces():
    out = replay(
        "trailing_profit",
        [1.0, 1.10, 1.16, 1.10, 1.08],
        trailing_activation_pct=0.08,
        trailing_distance_pct=0.04,
    )
    assert out.exit_reason == "trailing_profit"

def test_trailing_stop_can_exit_without_profit_activation():
    out = replay(
        "trailing_stop",
        [1.0, 1.03, 0.98, 0.97],
        trailing_distance_pct=0.04,
    )
    assert out.exit_reason == "trailing_stop"

def test_hybrid_preserves_fixed_and_trailing_logic():
    out = replay(
        "hybrid",
        [1.0, 1.10, 1.16, 1.10, 1.09],
        take_profit_pct=0.25,
        trailing_activation_pct=0.08,
        trailing_distance_pct=0.04,
    )
    assert out.exit_reason == "hybrid_trailing"

def test_break_even_exit():
    out = replay(
        "break_even",
        [1.0, 1.08, 1.0, 0.99],
        break_even_activation_pct=0.06,
    )
    assert out.exit_reason == "break_even"

def test_partial_exit_records_partial_then_closes():
    out = replay(
        "partial_exit",
        [1.0, 1.11, 1.15, 1.21],
        partial_take_profit_pct=0.10,
        partial_fraction=0.50,
        take_profit_pct=0.20,
    )
    assert out.partial_exit_count == 1
    assert out.exit_reason == "take_profit"
    assert len(out.exit_fills) >= 2

def test_dynamic_exit_tightens_after_gain():
    out = replay(
        "dynamic_exit",
        [1.0, 1.12, 1.07, 1.06],
        dynamic_tighten_after_pct=0.10,
        dynamic_stop_pct=0.03,
    )
    assert out.exit_reason == "dynamic_trailing"

def test_momentum_exit_uses_observed_path_momentum():
    path = bars(
        [1.0, 1.03, 1.02],
        momenta=[0.02, 0.01, -0.03],
    )
    out = replay_counterfactual(
        opportunity_id="opp",
        correlation_group_id="corr",
        evaluation_id="eval",
        strategy_id="s",
        ruleset_fingerprint="r",
        decision="ENTER",
        position_size_usd=100,
        path=path,
        exit_plan=ExitPlan(
            architecture="momentum_exit",
            momentum_exit_threshold=-0.02,
        ),
    )
    assert out.exit_reason == "momentum_exit"

def test_liquidity_exit_responds_to_deterioration():
    path = bars(
        [1.0, 1.02, 1.01],
        liquidities=[100000, 90000, 50000],
    )
    out = replay_counterfactual(
        opportunity_id="opp",
        correlation_group_id="corr",
        evaluation_id="eval",
        strategy_id="s",
        ruleset_fingerprint="r",
        decision="ENTER",
        position_size_usd=100,
        path=path,
        exit_plan=ExitPlan(
            architecture="liquidity_exit",
            liquidity_exit_fraction=0.60,
        ),
    )
    assert out.exit_reason == "liquidity_exit"

def test_time_exit_uses_bar_limit():
    out = replay(
        "time_exit",
        [1.0, 1.01, 1.02, 1.03],
        time_limit_bars=2,
    )
    assert out.exit_reason == "time_exit"
    assert out.bars_held == 2

def test_entry_rejected_below_minimum_liquidity():
    path = bars([1.0, 1.2], liquidities=[1000, 1000])
    out = replay_counterfactual(
        opportunity_id="opp",
        correlation_group_id="corr",
        evaluation_id="eval",
        strategy_id="s",
        ruleset_fingerprint="r",
        decision="ENTER",
        position_size_usd=100,
        path=path,
        exit_plan=ExitPlan(architecture="fixed_tp_sl"),
    )
    assert out.status == "entry_rejected"
    assert out.exit_reason == "insufficient_liquidity"

def test_large_order_is_partial_fill_not_fake_infinite_liquidity():
    path = bars([1.0, 1.3], liquidities=[10000, 10000])
    out = replay_counterfactual(
        opportunity_id="opp",
        correlation_group_id="corr",
        evaluation_id="eval",
        strategy_id="s",
        ruleset_fingerprint="r",
        decision="ENTER",
        position_size_usd=1000,
        path=path,
        exit_plan=ExitPlan(architecture="fixed_tp_sl"),
    )
    assert out.entry_fill["partial_fill"] is True
    assert out.entry_filled_usd == pytest.approx(200.0)

def test_fees_slippage_and_latency_reduce_outcome():
    out = replay("fixed_tp_sl", [1.0, 1.21, 1.21])
    assert out.total_fees_usd > 0
    assert out.entry_fill["slippage_pct"] > 0
    assert out.entry_fill["latency_ms"] > 0
    assert out.realized_return_pct < 21.0

def test_wait_and_reject_do_not_fabricate_trades():
    path = bars([1.0, 2.0])
    for decision in ("WAIT", "REJECT"):
        out = replay_counterfactual(
            opportunity_id="opp",
            correlation_group_id="corr",
            evaluation_id="eval_" + decision,
            strategy_id="s",
            ruleset_fingerprint="r",
            decision=decision,
            position_size_usd=100,
            path=path,
            exit_plan=ExitPlan(architecture="fixed_tp_sl"),
        )
        assert out.status == "not_entered"
        assert out.entry_filled_usd == 0
        assert out.realized_pnl_usd == 0

def test_outcome_identity_is_deterministic():
    a = replay("fixed_tp_sl", [1.0, 1.21])
    b = replay("fixed_tp_sl", [1.0, 1.21])
    assert a.outcome_id == b.outcome_id
    assert a.path_fingerprint == b.path_fingerprint
    assert a.assumptions_fingerprint == b.assumptions_fingerprint

def test_exit_variants_share_one_opportunity():
    path = bars([1.0, 1.12, 1.07, 1.22])
    result = compare_exit_architectures(
        opportunity_id="opp_shared",
        correlation_group_id="corr_shared",
        evaluation_id="eval_shared",
        strategy_id="strategy_shared",
        ruleset_fingerprint="rules_shared",
        position_size_usd=100,
        path=path,
        plans=(
            ExitPlan("fixed_tp_sl"),
            ExitPlan("trailing_profit"),
            ExitPlan("trailing_stop"),
            ExitPlan("hybrid"),
        ),
    )
    assert result["independent_opportunity_count"] == 1
    assert result["counterfactual_outcome_count"] == 4
    assert {x.opportunity_id for x in result["outcomes"]} == {"opp_shared"}

def test_correlated_outcome_aggregation_counts_opportunities_not_variants():
    path = bars([1.0, 1.12, 1.07, 1.22])
    result = compare_exit_architectures(
        opportunity_id="opp_shared",
        correlation_group_id="corr_shared",
        evaluation_id="eval_shared",
        strategy_id="strategy_shared",
        ruleset_fingerprint="rules_shared",
        position_size_usd=100,
        path=path,
        plans=tuple(ExitPlan(name) for name in SUPPORTED_EXIT_ARCHITECTURES),
    )
    summary = aggregate_correlated_outcomes(result["outcomes"])
    assert summary["counterfactual_outcomes"] == 10
    assert summary["independent_opportunities"] == 1

def test_mfe_and_mae_are_market_path_diagnostics_not_decision_inputs():
    out = replay("fixed_tp_sl", [1.0, 1.05, 0.95, 1.01])
    assert out.mfe_pct == pytest.approx(5.0)
    assert out.mae_pct == pytest.approx(-5.0)
    assert out.independent_market_observation is False

def test_assumption_changes_change_identity():
    path = bars([1.0, 1.21])
    common = dict(
        opportunity_id="opp",
        correlation_group_id="corr",
        evaluation_id="eval",
        strategy_id="s",
        ruleset_fingerprint="r",
        decision="ENTER",
        position_size_usd=100,
        path=path,
        exit_plan=ExitPlan("fixed_tp_sl"),
    )
    a = replay_counterfactual(**common)
    b = replay_counterfactual(
        **common,
        assumptions=replace(ExecutionAssumptions(), latency_ms=500),
    )
    assert a.outcome_id != b.outcome_id
    assert a.assumptions_fingerprint != b.assumptions_fingerprint

def test_comparison_does_not_declare_an_exit_winner_by_construction():
    result = compare_exit_architectures(
        opportunity_id="opp",
        correlation_group_id="corr",
        evaluation_id="eval",
        strategy_id="s",
        ruleset_fingerprint="r",
        position_size_usd=100,
        path=bars([1.0, 1.1, 1.05]),
        plans=(
            ExitPlan("fixed_tp_sl"),
            ExitPlan("trailing_profit"),
            ExitPlan("hybrid"),
        ),
    )
    assert "winner" not in result
    assert "best_exit" not in result


def test_full_sell_with_adverse_slippage_does_not_leave_phantom_position():
    path = bars([1.0, 1.06], liquidities=[100000, 100000])
    out = replay_counterfactual(
        opportunity_id="opp_full_close",
        correlation_group_id="corr_full_close",
        evaluation_id="eval_full_close",
        strategy_id="strategy_full_close",
        ruleset_fingerprint="rules_full_close",
        decision="ENTER",
        position_size_usd=100,
        path=path,
        exit_plan=ExitPlan(
            architecture="fixed_tp_sl",
            take_profit_pct=0.05,
        ),
    )
    assert out.entry_fill["slippage_pct"] > 0
    assert out.exit_fills
    assert out.status == "closed"
    assert out.exit_reason == "take_profit"
