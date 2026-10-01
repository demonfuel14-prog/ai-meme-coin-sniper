from __future__ import annotations

from pathlib import Path

import python.phase23_evolution_engine as p23
import python.profitability_first_evolution as pfe


def strategy():
    return p23._new_strategy(
        0,
        0,
        p23.get_default_strategy_parameters(),
    )


def metric(
    *,
    samples=30,
    expectancy=1.0,
    profit_factor=1.5,
    drawdown=10.0,
    stability=5.0,
    win_rate=50.0,
    wilson=40.0,
):
    return {
        "profitability_samples":
            samples,

        "after_fee_expectancy":
            expectancy,

        "after_fee_profit_factor":
            profit_factor,

        "after_fee_max_drawdown":
            drawdown,

        "pnl_stability_stddev":
            stability,

        "after_fee_win_rate":
            win_rate,

        "after_fee_wilson_lower_95":
            wilson,
    }


def test_contract_is_research_only():
    data = pfe.status()

    assert data[
        "research_only"
    ] is True

    assert data[
        "simulation_only"
    ] is True

    assert data[
        "automatic_production_promotion_allowed"
    ] is False

    assert data[
        "manual_champion_promotion_required"
    ] is True

    assert data[
        "live_execution_allowed"
    ] is False


def test_ranking_version():
    assert (
        p23.PROFITABILITY_FIRST_RANKING_VERSION
        ==
        "phase24_profitability_first_ranking_v1"
    )


def test_fee_model_is_existing_execution_model():
    config = (
        p23._profitability_fee_config()
    )

    assert (
        config[
            "trading_fee_pct"
        ]
        >= 0
    )

    assert (
        config[
            "network_fee_usd"
        ]
        >= 0
    )


def test_round_trip_fees_positive():
    fees = (
        p23._research_round_trip_fees(
            100.0,
            105.0,
        )
    )

    assert (
        fees[
            "total_fees_usd"
        ]
        > 0
    )


def test_close_records_after_fee_trade():
    item = strategy()

    item[
        "open_positions"
    ]["A"] = {
        "entry_price":
            1.0,

        "position_size_usd":
            100.0,
    }

    p23._close_position(
        item,
        "A",
        1.10,
        "TEST",
    )

    assert (
        item[
            "closed_trades"
        ]
        == 1
    )

    assert (
        len(
            item[
                "after_fee_trade_pnls"
            ]
        )
        == 1
    )

    assert (
        item[
            "total_research_fees_usd"
        ]
        > 0
    )

    assert (
        item[
            "after_fee_trade_pnls"
        ][0]
        < 10.0
    )


def test_small_gross_gain_can_be_after_fee_loss():
    item = strategy()

    item[
        "open_positions"
    ]["A"] = {
        "entry_price":
            1.0,

        "position_size_usd":
            100.0,
    }

    p23._close_position(
        item,
        "A",
        1.001,
        "TEST",
    )

    assert (
        item[
            "realized_pnl"
        ]
        > 0
    )

    assert (
        item[
            "after_fee_trade_pnls"
        ][0]
        < 0
    )


def test_legacy_metrics_remain_backward_compatible():
    item = strategy()

    item[
        "closed_trades"
    ] = 10

    item[
        "wins"
    ] = 8

    item[
        "gross_profit"
    ] = 80.0

    item[
        "gross_loss"
    ] = 20.0

    item[
        "realized_pnl"
    ] = 60.0

    result = p23._metrics(
        item
    )

    assert (
        result[
            "trades"
        ]
        == 10
    )

    assert (
        result[
            "wins"
        ]
        == 8
    )

    assert (
        result[
            "expectancy"
        ]
        == 6.0
    )

    assert (
        result[
            "profit_factor"
        ]
        == 4.0
    )


def test_legacy_history_not_faked_as_after_fee():
    item = strategy()

    item[
        "closed_trades"
    ] = 100

    item[
        "wins"
    ] = 90

    item[
        "gross_profit"
    ] = 1000.0

    item[
        "gross_loss"
    ] = 10.0

    item[
        "realized_pnl"
    ] = 990.0

    result = p23._metrics(
        item
    )

    assert (
        result[
            "trades"
        ]
        == 100
    )

    assert (
        result[
            "profitability_samples"
        ]
        == 0
    )

    assert (
        result[
            "after_fee_realized_pnl"
        ]
        == 0.0
    )

    assert (
        result[
            "legacy_gross_evidence_used_as_after_fee"
        ]
        is False
    )


def test_after_fee_expectancy():
    item = strategy()

    item[
        "after_fee_trade_pnls"
    ] = [
        10.0,
        -4.0,
    ]

    result = p23._metrics(
        item
    )

    assert (
        result[
            "after_fee_expectancy"
        ]
        == 3.0
    )


def test_after_fee_profit_factor():
    item = strategy()

    item[
        "after_fee_trade_pnls"
    ] = [
        10.0,
        5.0,
        -5.0,
    ]

    result = p23._metrics(
        item
    )

    assert (
        result[
            "after_fee_profit_factor"
        ]
        == 3.0
    )


def test_after_fee_drawdown():
    item = strategy()

    item[
        "after_fee_trade_pnls"
    ] = [
        10.0,
        -3.0,
        -4.0,
        2.0,
    ]

    result = p23._metrics(
        item
    )

    assert (
        result[
            "after_fee_max_drawdown"
        ]
        == 7.0
    )


def test_stability_is_reported():
    item = strategy()

    item[
        "after_fee_trade_pnls"
    ] = [
        1.0,
        2.0,
        3.0,
    ]

    result = p23._metrics(
        item
    )

    assert (
        result[
            "pnl_stability_stddev"
        ]
        > 0
    )


def test_positive_edge_beats_high_win_negative_edge():
    high_win_bad = metric(
        expectancy=-1.0,
        profit_factor=0.8,
        win_rate=90.0,
        wilson=80.0,
    )

    lower_win_good = metric(
        expectancy=2.0,
        profit_factor=1.5,
        win_rate=45.0,
        wilson=30.0,
    )

    assert (
        p23._rank_key(
            lower_win_good
        )
        >
        p23._rank_key(
            high_win_bad
        )
    )


def test_expectancy_precedes_win_rate():
    higher_expectancy = metric(
        expectancy=3.0,
        win_rate=40.0,
    )

    higher_win_rate = metric(
        expectancy=2.0,
        win_rate=90.0,
    )

    assert (
        p23._rank_key(
            higher_expectancy
        )
        >
        p23._rank_key(
            higher_win_rate
        )
    )


def test_profit_factor_breaks_expectancy_tie():
    better = metric(
        expectancy=2.0,
        profit_factor=2.0,
    )

    worse = metric(
        expectancy=2.0,
        profit_factor=1.2,
    )

    assert (
        p23._rank_key(
            better
        )
        >
        p23._rank_key(
            worse
        )
    )


def test_lower_drawdown_breaks_pf_tie():
    lower = metric(
        drawdown=5.0,
    )

    higher = metric(
        drawdown=20.0,
    )

    assert (
        p23._rank_key(
            lower
        )
        >
        p23._rank_key(
            higher
        )
    )


def test_lower_volatility_breaks_drawdown_tie():
    stable = metric(
        stability=2.0,
    )

    volatile = metric(
        stability=10.0,
    )

    assert (
        p23._rank_key(
            stable
        )
        >
        p23._rank_key(
            volatile
        )
    )


def test_win_rate_is_secondary_tiebreaker():
    higher_win = metric(
        win_rate=60.0,
    )

    lower_win = metric(
        win_rate=50.0,
    )

    assert (
        p23._rank_key(
            higher_win
        )
        >
        p23._rank_key(
            lower_win
        )
    )


def test_legacy_only_population_cannot_promote():
    state = (
        p23._default_state()
    )

    for item in state[
        "population"
    ]:
        item[
            "closed_trades"
        ] = 100

        item[
            "wins"
        ] = 100

        item[
            "gross_profit"
        ] = 1000.0

        item[
            "realized_pnl"
        ] = 1000.0

    board = (
        p23._leaderboard(
            state
        )
    )

    assert all(
        item[
            "promotion_eligible"
        ]
        is False
        for item in board
    )


def test_after_fee_evidence_can_pass_profitability_gate():
    state = (
        p23._default_state()
    )

    first = state[
        "population"
    ][0]

    first[
        "after_fee_trade_pnls"
    ] = [
        2.0
        for _ in range(
            p23.MIN_TRADES_TO_RANK
        )
    ]

    board = (
        p23._leaderboard(
            state
        )
    )

    selected = next(
        item
        for item in board
        if (
            item[
                "strategy_id"
            ]
            ==
            first[
                "strategy_id"
            ]
        )
    )

    assert (
        selected[
            "profitability_gate_passed"
        ]
        is True
    )

    assert (
        selected[
            "automatic_promotion_allowed"
        ]
        is False
    )

    assert (
        selected[
            "promotion_remains_manual"
        ]
        is True
    )


def test_evolution_waits_for_after_fee_evidence():
    state = (
        p23._default_state()
    )

    generation = state[
        "generation"
    ]

    p23._evolve(
        state
    )

    assert (
        state[
            "generation"
        ]
        == generation
    )

    assert (
        state[
            "profitability_evolution_waiting_for_after_fee_evidence"
        ]
        is True
    )


def test_manual_promotion_source_still_requires_promote():
    source = Path(
        "python/phase23_evolution_engine.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    assert (
        'confirmation != "PROMOTE"'
        in source
    )

    assert (
        "automatic_production_promotion_allowed"
        in source
    )


def test_wrapper_marks_win_rate_secondary():
    result = pfe.status()

    assert (
        result[
            "win_rate_is_primary"
        ]
        is False
    )

    assert (
        result[
            "win_rate_is_secondary"
        ]
        is True
    )

    assert (
        result[
            "automatic_production_promotion_allowed"
        ]
        is False
    )

    assert (
        result[
            "manual_champion_promotion_required"
        ]
        is True
    )
