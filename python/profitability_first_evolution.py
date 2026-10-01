from __future__ import annotations

from typing import Any

import python.phase23_evolution_engine as evolution

from python.execution_simulator import (
    get_execution_model_config,
)

from python.walk_forward_overfitting_protection import (
    status as walk_forward_status,
)


VERSION = (
    "phase24_profitability_first_evolution_v1"
)

RESEARCH_ONLY = True
SIMULATION_ONLY = True
AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED = False
MANUAL_CHAMPION_PROMOTION_REQUIRED = True
LIVE_EXECUTION_ALLOWED = False


def _fresh_leaderboard(
) -> list[dict[str, Any]]:
    state = evolution._load_json(
        evolution.STATE_PATH,
        {},
    )

    if not isinstance(
        state,
        dict,
    ):
        return []

    population = state.get(
        "population"
    )

    if not isinstance(
        population,
        list,
    ):
        return []

    return evolution._leaderboard(
        state
    )


def status() -> dict[str, Any]:
    board = (
        _fresh_leaderboard()
    )

    leader = (
        board[0]
        if board
        else None
    )

    walk_forward = (
        walk_forward_status()
    )

    fee_model = (
        get_execution_model_config()
    )

    minimum = int(
        evolution.MIN_TRADES_TO_RANK
    )

    samples = (
        int(
            leader.get(
                "profitability_samples",
                0,
            )
            or 0
        )
        if leader
        else 0
    )

    return {
        "version":
            VERSION,

        "ranking_version":
            evolution.PROFITABILITY_FIRST_RANKING_VERSION,

        "research_only":
            RESEARCH_ONLY,

        "simulation_only":
            SIMULATION_ONLY,

        "after_fee_metrics":
            True,

        "win_rate_is_primary":
            False,

        "win_rate_is_secondary":
            True,

        "ranking_priority": [
            "after_fee_sample_sufficiency",
            "positive_after_fee_edge",
            "after_fee_expectancy",
            "after_fee_profit_factor",
            "lower_after_fee_max_drawdown",
            "lower_pnl_volatility",
            "after_fee_win_rate_secondary",
            "after_fee_confidence_secondary",
        ],

        "automatic_production_promotion_allowed":
            AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED,

        "manual_champion_promotion_required":
            MANUAL_CHAMPION_PROMOTION_REQUIRED,

        "live_execution_allowed":
            LIVE_EXECUTION_ALLOWED,

        "minimum_profitability_samples":
            minimum,

        "leader_profitability_samples":
            samples,

        "profitability_sample_ready":
            samples >= minimum,

        "leader":
            leader,

        "top5":
            board,

        "walk_forward": {
            "status":
                walk_forward.get(
                    "status",
                    "COLLECTING",
                ),

            "validation_ready":
                walk_forward.get(
                    "validation_ready",
                    False,
                ),

            "unseen_evidence_sufficient":
                walk_forward.get(
                    "unseen_evidence_sufficient",
                    False,
                ),

            "sealed_forward_opened":
                walk_forward.get(
                    "sealed_forward_opened",
                    False,
                ),

            "sealed_forward_performance_exposed":
                walk_forward.get(
                    "sealed_forward_performance_exposed",
                    False,
                ),
        },

        "execution_fee_model": {
            "version":
                fee_model.get(
                    "version"
                ),

            "trading_fee_pct":
                fee_model.get(
                    "default_trading_fee_pct"
                ),

            "network_fee_usd":
                fee_model.get(
                    "default_network_fee_usd"
                ),
        },

        "legacy_evidence_policy": {
            "preserved":
                True,

            "silently_reclassified_as_after_fee":
                False,
        },
    }
