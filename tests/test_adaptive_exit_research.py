from datetime import (
    datetime,
    timedelta,
    timezone,
)

from python.adaptive_exit_research import (
    MIN_LEADER_EPISODES,
    SAFETY,
    build_exit_episodes,
    simulate_break_even,
    simulate_fixed_tp_sl,
    simulate_momentum_exit,
    simulate_partial_exit,
    simulate_time_exit,
    simulate_trailing_stop,
    status,
    summarize_results,
)


START = datetime(
    2026,
    10,
    1,
    tzinfo=timezone.utc,
)


def point(
    minute,
    price,
    *,
    momentum=None,
    liquidity=100_000.0,
):
    return {
        "timestamp": (
            START
            + timedelta(
                minutes=minute
            )
        ),
        "price": price,
        "liquidity_usd": liquidity,
        "price_change_m5_pct": momentum,
    }


def episode_result(
    pnl,
    variant,
):
    return {
        "variants": {
            variant: {
                "after_fee_pnl_usd": pnl,
                "total_fees_usd": 0.5,
            }
        }
    }


def test_safety_contract_is_research_only():
    assert SAFETY[
        "research_only"
    ] is True

    assert SAFETY[
        "simulation_only"
    ] is True

    assert SAFETY[
        "controls_production_exits"
    ] is False

    assert SAFETY[
        "mutates_paper_history"
    ] is False

    assert SAFETY[
        "production_champion_mutation_allowed"
    ] is False

    assert SAFETY[
        "automatic_production_promotion_allowed"
    ] is False

    assert SAFETY[
        "live_execution_allowed"
    ] is False


def test_fixed_take_profit_can_exit():
    result = simulate_fixed_tp_sl(
        [
            point(0, 1.00),
            point(1, 1.10),
        ]
    )

    assert result[
        "exit_reason"
    ] == "fixed_take_profit"

    assert result[
        "after_fee_pnl_usd"
    ] > 0


def test_fixed_stop_loss_can_exit():
    result = simulate_fixed_tp_sl(
        [
            point(0, 1.00),
            point(1, 0.70),
        ]
    )

    assert result[
        "exit_reason"
    ] == "fixed_stop_loss"

    assert result[
        "after_fee_pnl_usd"
    ] < 0


def test_trailing_stop_protects_reversal():
    result = simulate_trailing_stop(
        [
            point(0, 1.00),
            point(1, 1.20),
            point(2, 1.08),
        ]
    )

    assert result[
        "exit_reason"
    ] == "trailing_stop"


def test_break_even_activates_after_gain():
    result = simulate_break_even(
        [
            point(0, 1.00),
            point(1, 1.12),
            point(2, 1.00),
        ]
    )

    assert result[
        "exit_reason"
    ] == "break_even_stop"


def test_momentum_exit_requires_deterioration():
    result = simulate_momentum_exit(
        [
            point(0, 1.00),
            point(
                1,
                1.08,
                momentum=3.0,
            ),
            point(
                2,
                1.05,
                momentum=-6.0,
            ),
            point(
                3,
                1.02,
                momentum=-7.0,
            ),
        ]
    )

    assert result[
        "exit_reason"
    ] == "momentum_deterioration"


def test_time_exit_uses_elapsed_time():
    result = simulate_time_exit(
        [
            point(0, 1.00),
            point(5, 1.02),
            point(16, 1.03),
        ]
    )

    assert result[
        "exit_reason"
    ] == "time_exit"


def test_partial_exit_records_partial_take_profit():
    result = simulate_partial_exit(
        [
            point(0, 1.00),
            point(1, 1.12),
            point(2, 1.20),
            point(3, 1.08),
        ]
    )

    assert result[
        "partial_exit_count"
    ] == 1

    assert result[
        "exit_fees_usd"
    ] > 0


def test_after_fee_accounting_includes_entry_and_exit_fees():
    result = simulate_fixed_tp_sl(
        [
            point(0, 1.00),
            point(1, 1.10),
        ]
    )

    assert result[
        "entry_fees_usd"
    ] > 0

    assert result[
        "exit_fees_usd"
    ] > 0

    assert result[
        "total_fees_usd"
    ] == (
        result[
            "entry_fees_usd"
        ]
        + result[
            "exit_fees_usd"
        ]
    )


def test_build_exit_episode_uses_only_post_entry_observations():
    market = {
        "tokens": {
            "abc": {
                "observations": [
                    {
                        "observed_at": (
                            START
                            - timedelta(
                                minutes=1
                            )
                        ).isoformat(),
                        "address": "abc",
                        "symbol": "ABC",
                        "price": 0.90,
                        "liquidity_usd": 100_000,
                    },
                    {
                        "observed_at": (
                            START
                            + timedelta(
                                minutes=1
                            )
                        ).isoformat(),
                        "address": "abc",
                        "symbol": "ABC",
                        "price": 1.05,
                        "liquidity_usd": 100_000,
                    },
                    {
                        "observed_at": (
                            START
                            + timedelta(
                                minutes=2
                            )
                        ).isoformat(),
                        "address": "abc",
                        "symbol": "ABC",
                        "price": 1.10,
                        "liquidity_usd": 100_000,
                    },
                ]
            }
        }
    }

    paper = {
        "closed_trades": [
            {
                "status": "closed",
                "address": "abc",
                "symbol": "ABC",
                "opened_at": (
                    START.isoformat()
                ),
                "market_price_at_signal": 1.00,
                "liquidity_at_entry": 100_000,
                "strategy_version": "strategy_16",
            }
        ]
    }

    episodes = build_exit_episodes(
        market,
        paper,
    )

    assert len(episodes) == 1

    path = episodes[0][
        "path"
    ]

    assert len(path) == 3

    assert path[0][
        "price"
    ] == 1.00

    assert all(
        row["timestamp"] >= START
        for row in path
    )


def test_summary_reports_profit_factor_drawdown_and_expectancy():
    rows = [
        {
            "variants": {
                "fixed_tp_sl": {
                    "after_fee_pnl_usd": 10.0,
                    "total_fees_usd": 1.0,
                }
            }
        },
        {
            "variants": {
                "fixed_tp_sl": {
                    "after_fee_pnl_usd": -5.0,
                    "total_fees_usd": 1.0,
                }
            }
        },
    ]

    summary = summarize_results(
        rows
    )

    fixed = next(
        item
        for item in summary
        if item[
            "variant"
        ] == "fixed_tp_sl"
    )

    assert fixed[
        "episodes"
    ] == 2

    assert fixed[
        "profit_factor"
    ] == 2.0

    assert fixed[
        "after_fee_expectancy_usd"
    ] == 2.5

    assert fixed[
        "max_drawdown_usd"
    ] == 5.0


def test_status_requires_sample_before_validated_leader():
    market = {
        "tokens": {
            "abc": {
                "observations": [
                    {
                        "observed_at": (
                            START
                            + timedelta(
                                minutes=1
                            )
                        ).isoformat(),
                        "address": "abc",
                        "price": 1.05,
                        "liquidity_usd": 100_000,
                    },
                    {
                        "observed_at": (
                            START
                            + timedelta(
                                minutes=2
                            )
                        ).isoformat(),
                        "address": "abc",
                        "price": 1.10,
                        "liquidity_usd": 100_000,
                    },
                ]
            }
        }
    }

    paper = {
        "closed_trades": [
            {
                "status": "closed",
                "address": "abc",
                "opened_at": (
                    START.isoformat()
                ),
                "market_price_at_signal": 1.00,
                "liquidity_at_entry": 100_000,
                "strategy_version": "strategy_16",
            }
        ]
    }

    result = status(
        market_state=market,
        paper_payload=paper,
    )

    assert result[
        "eligible_episodes"
    ] == 1

    assert result[
        "provisional_research_leader"
    ] is not None

    assert result[
        "validated_research_leader"
    ] is None

    assert result[
        "leader_validation_status"
    ] == "INSUFFICIENT_RESEARCH_SAMPLE"

    assert (
        result[
            "minimum_leader_episodes"
        ]
        == MIN_LEADER_EPISODES
    )


def test_empty_evidence_collects_without_claiming_leader():
    result = status(
        market_state={
            "tokens": {}
        },
        paper_payload={
            "closed_trades": []
        },
    )

    assert result[
        "status"
    ] == "collecting"

    assert result[
        "eligible_episodes"
    ] == 0

    assert result[
        "provisional_research_leader"
    ] is None

    assert result[
        "validated_research_leader"
    ] is None
