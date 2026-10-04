from __future__ import annotations

import math
import pytest

from python.foundry_performance_ranking import (
    AUTOMATIC_PRODUCTION_PROMOTION,
    CHAMPION_MUTATION_AUTHORITY,
    PAPER_HISTORY_MUTATION_AUTHORITY,
    REAL_MONEY_EXECUTION_AUTHORITY,
    WALLET_AUTHORITY,
    PERFORMANCE_RANKING_VERSION,
    RANKING_POLICY_VERSION,
    RankingConfig,
    calculate_strategy_performance,
    compare_paired_outcomes,
    normalize_outcome,
    rank_strategies,
    ranking_manifest,
)


def outcome(strategy, i, pnl, ret=None, decision="ENTER", executed=True, outcome_id=None):
    return {
        "strategy_id": strategy,
        "opportunity_id": f"opp_{i:04d}",
        "outcome_id": outcome_id or f"out_{strategy}_{i:04d}",
        "decision": decision,
        "executed": executed,
        "net_pnl_usd": pnl,
        "return_pct": ret if ret is not None else (pnl if pnl is not None else None),
        "total_fees_usd": 0.31 if executed else 0.0,
        "correlation_group_id": f"opp_{i:04d}",
    }


def config(**kwargs):
    base = dict(
        min_independent_opportunities=1,
        min_executed_trades=1,
        min_profit_factor=0.0,
        min_expectancy_usd=-999.0,
        max_drawdown_pct=999.0,
    )
    base.update(kwargs)
    return RankingConfig(**base)


def test_versions():
    assert PERFORMANCE_RANKING_VERSION == "phase24_foundry_performance_ranking_v1"
    assert RANKING_POLICY_VERSION == "phase24_profitability_first_ranking_v1"


def test_authority_is_absent():
    assert AUTOMATIC_PRODUCTION_PROMOTION is False
    assert CHAMPION_MUTATION_AUTHORITY is False
    assert PAPER_HISTORY_MUTATION_AUTHORITY is False
    assert WALLET_AUTHORITY is False
    assert REAL_MONEY_EXECUTION_AUTHORITY is False


def test_normalize_mapping():
    row = normalize_outcome(outcome("s1", 1, 3.5, 3.5))
    assert row.strategy_id == "s1"
    assert row.opportunity_id == "opp_0001"
    assert row.executed is True
    assert row.net_pnl_usd == 3.5


def test_missing_opportunity_rejected():
    with pytest.raises(ValueError):
        normalize_outcome({"strategy_id": "s", "net_pnl_usd": 1})


def test_wait_has_no_trade_pnl():
    row = normalize_outcome(outcome("s", 1, None, decision="WAIT", executed=False))
    assert row.executed is False
    assert row.net_pnl_usd is None


def test_basic_metrics():
    rows = [outcome("s", 1, 10), outcome("s", 2, -5), outcome("s", 3, 5)]
    p = calculate_strategy_performance(rows, config=config())
    assert p.executed_trades == 3
    assert p.wins == 2
    assert p.losses == 1
    assert p.total_net_pnl_usd == 10
    assert p.expectancy_usd == pytest.approx(10 / 3)
    assert p.profit_factor == pytest.approx(3.0)


def test_all_wins_profit_factor_infinite():
    p = calculate_strategy_performance([outcome("s", i, 2) for i in range(3)], config=config())
    assert math.isinf(p.profit_factor)


def test_all_flat_profit_factor_none():
    p = calculate_strategy_performance([outcome("s", i, 0) for i in range(3)], config=config())
    assert p.profit_factor is None


def test_independent_opportunity_count_dedupes_correlated_variants():
    rows = []
    for i in range(40):
        for variant in range(4):
            x = outcome("s", i, 1, outcome_id=f"o_{i}_{variant}")
            rows.append(x)
    p = calculate_strategy_performance(rows, config=config())
    assert p.correlated_outcomes == 160
    assert p.independent_opportunities == 40


def test_duplicate_outcome_identity_is_deduped():
    x = outcome("s", 1, 2)
    p = calculate_strategy_performance([x, dict(x)], config=config())
    assert p.correlated_outcomes == 1


def test_conflicting_duplicate_outcome_rejected():
    a = outcome("s", 1, 2, outcome_id="same")
    b = outcome("s", 1, 3, outcome_id="same")
    with pytest.raises(ValueError):
        calculate_strategy_performance([a, b], config=config())


def test_multiple_strategy_ids_rejected():
    with pytest.raises(ValueError):
        calculate_strategy_performance([outcome("a", 1, 1), outcome("b", 2, 1)], config=config())


def test_default_independent_sample_gate():
    rows = [outcome("s", i, 2 if i % 2 == 0 else -1) for i in range(29)]
    p = calculate_strategy_performance(rows)
    assert not p.eligible_for_ranking
    assert "insufficient_independent_opportunities" in p.gate_failures


def test_default_trade_sample_gate():
    rows = [outcome("s", i, (2 if i < 19 else None), executed=(i < 19), decision=("ENTER" if i < 19 else "WAIT")) for i in range(30)]
    p = calculate_strategy_performance(rows)
    assert not p.eligible_for_ranking
    assert "insufficient_executed_trades" in p.gate_failures


def test_positive_expectancy_gate():
    rows = [outcome("s", i, -1) for i in range(30)]
    p = calculate_strategy_performance(rows)
    assert "non_positive_after_fee_expectancy" in p.gate_failures


def test_profit_factor_gate():
    rows = [outcome("s", i, 1 if i < 10 else -2) for i in range(30)]
    p = calculate_strategy_performance(rows)
    assert "profit_factor_below_floor" in p.gate_failures


def test_drawdown_gate():
    rows = [outcome("s", i, 10 if i < 20 else -20) for i in range(30)]
    p = calculate_strategy_performance(rows, config=RankingConfig(max_drawdown_pct=5.0))
    assert "drawdown_above_ceiling" in p.gate_failures


def test_eligible_profitable_strategy():
    rows = [outcome("s", i, 3 if i % 3 else -1) for i in range(40)]
    p = calculate_strategy_performance(rows)
    assert p.eligible_for_ranking


def test_profitability_first_beats_high_win_rate_loser():
    high_wr_loser = [outcome("high_wr", i, 1 if i < 36 else -12) for i in range(40)]
    lower_wr_profitable = [outcome("profit", i, 5 if i < 24 else -2) for i in range(40)]
    a = calculate_strategy_performance(high_wr_loser, config=config())
    b = calculate_strategy_performance(lower_wr_profitable, config=config())
    ranked = rank_strategies([a, b])
    assert a.win_rate_pct > b.win_rate_pct
    assert b.expectancy_usd > a.expectancy_usd
    assert ranked[0].strategy_id == "profit"


def test_eligible_strategy_ranks_above_ineligible():
    good = calculate_strategy_performance([outcome("good", i, 3 if i % 3 else -1) for i in range(40)])
    bad = calculate_strategy_performance([outcome("bad", i, 100) for i in range(5)])
    assert good.eligible_for_ranking
    assert not bad.eligible_for_ranking
    assert rank_strategies([bad, good])[0].strategy_id == "good"


def test_paired_comparison_only_shared_opportunities():
    a = [outcome("a", i, 3) for i in range(10)]
    b = [outcome("b", i, 1) for i in range(5, 15)]
    c = compare_paired_outcomes(a, b)
    assert c.shared_opportunities == 5
    assert c.a_wins == 5
    assert c.b_wins == 0
    assert c.mean_pnl_delta_usd == 2


def test_paired_comparison_excludes_nonexecuted():
    a = [outcome("a", 1, 3), outcome("a", 2, None, decision="WAIT", executed=False)]
    b = [outcome("b", 1, 1), outcome("b", 2, 10)]
    c = compare_paired_outcomes(a, b)
    assert c.shared_opportunities == 1


def test_consistency_bounded():
    p = calculate_strategy_performance([outcome("s", i, 3 if i % 2 else -1) for i in range(40)], config=config())
    assert 0 <= p.consistency_score <= 1
    assert 0 <= p.positive_period_fraction <= 1


def test_volatility_reported():
    p = calculate_strategy_performance([outcome("s", i, float(i % 5) - 1) for i in range(20)], config=config())
    assert p.return_volatility_pct is not None
    assert p.return_volatility_pct >= 0


def test_manifest_scientific_boundaries():
    m = ranking_manifest()
    assert m["profitability_first"] is True
    assert m["after_fee_expectancy_primary"] is True
    assert m["win_rate_is_not_primary"] is True
    assert m["correlated_outcomes_are_not_independent_samples"] is True
    assert m["independent_sample_unit"] == "canonical_opportunity_id"
    assert m["automatic_production_promotion"] is False
    assert m["wallet_authority"] is False
    assert m["real_money_execution_authority"] is False


def test_config_validation():
    with pytest.raises(ValueError):
        RankingConfig(min_independent_opportunities=0).validate()


@pytest.mark.parametrize("count", [1, 4, 40, 240])
def test_correlated_variants_never_inflate_independent_count(count):
    rows = [outcome("s", 7, 1, outcome_id=f"variant_{i}") for i in range(count)]
    p = calculate_strategy_performance(rows, config=config())
    assert p.independent_opportunities == 1
    assert p.correlated_outcomes == count


@pytest.mark.parametrize("decision", ["WAIT", "REJECT"])
def test_nonentry_decisions_do_not_fabricate_profit(decision):
    rows = [outcome("s", i, None, decision=decision, executed=False) for i in range(30)]
    p = calculate_strategy_performance(rows, config=config())
    assert p.executed_trades == 0
    assert p.total_net_pnl_usd == 0
    assert p.expectancy_usd == 0


def test_counterfactual_aliases_skip_null_primary_fields():
    row = {
        "strategy_id": "candidate_live",
        "opportunity_id": "opp_live",
        "outcome_id": "out_live",
        "decision": "ENTER",
        "status": "closed",
        "net_pnl_usd": None,
        "return_pct": None,
        "realized_pnl_usd": 12.5,
        "realized_return_pct": 10.0,
        "total_fees_usd": 1.25,
    }

    perf = calculate_strategy_performance(
        [row],
        strategy_id="candidate_live",
        config=RankingConfig(
            min_independent_opportunities=1,
            min_executed_trades=1,
        ),
    )

    assert perf.executed_trades == 1
    assert perf.wins == 1
    assert perf.losses == 0
    assert perf.total_net_pnl_usd == 12.5
    assert perf.win_rate_pct == 100.0
    assert perf.mean_return_pct == 10.0
    assert perf.gross_profit_usd == 12.5


def test_not_entered_legacy_outcomes_are_not_counted_as_trades():
    rows = [
        {
            "strategy_id": "s",
            "opportunity_id": "reject-1",
            "outcome_id": "o-reject",
            "status": "not_entered",
            "exit_reason": "reject",
            "realized_pnl_usd": 0.0,
            "realized_return_pct": 0.0,
            "total_fees_usd": 0.0,
        },
        {
            "strategy_id": "s",
            "opportunity_id": "enter-1",
            "outcome_id": "o-enter",
            "status": "closed",
            "exit_reason": "take_profit",
            "realized_pnl_usd": 5.0,
            "realized_return_pct": 5.0,
            "total_fees_usd": 0.2,
        },
    ]
    perf = calculate_strategy_performance(rows, strategy_id="s")
    assert perf.independent_opportunities == 2
    assert perf.executed_trades == 1
    assert perf.wins == 1
    assert perf.breakeven == 0
    assert perf.total_net_pnl_usd == pytest.approx(5.0)
