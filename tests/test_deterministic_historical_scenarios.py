"""Deterministic historical-style Phase 4 Challenger scenarios.

These tests use fixed trade outcomes only. They contain no randomness,
network access, persistence, production scanner execution, or Champion
mutation.

The purpose is to replay representative historical-style performance
through the real Phase 4 calculation and decision pipeline.
"""

from python.challenger_testing import (
    compare_final_test_performance,
)
from python.experiment_contract import (
    DECISION_ACCEPTED,
    DECISION_PENDING,
    DECISION_REJECTED,
)
from python.experiment_decision import (
    evaluate_final_experiment_decision,
)
from python.experiment_evidence_requirements import (
    assess_experiment_evidence_requirements,
)
from python.experiment_metrics import (
    calculate_experiment_metrics,
)
from python.experiment_rejection_rules import (
    evaluate_experiment_rejection_rules,
)


ACCEPTED_CHAMPION_HISTORY = (
    -5.0,
    2.0,
    -4.0,
    3.0,
    -3.0,
    2.0,
    -2.0,
    1.0,
    -1.0,
    1.0,
)

ACCEPTED_CHALLENGER_HISTORY = (
    3.0,
    2.0,
    -1.0,
    4.0,
    3.0,
    -1.0,
    2.0,
    1.0,
    -1.0,
    2.0,
)

RISK_CHAMPION_HISTORY = (
    2.0,
    2.0,
    2.0,
    2.0,
    2.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
)

RISK_CHALLENGER_HISTORY = (
    0.6,
    0.6,
    0.6,
    0.6,
    0.6,
    0.6,
    0.6,
    0.6,
    0.6,
    -0.4,
)

INSUFFICIENT_CHAMPION_HISTORY = (
    -2.0,
    2.0,
    -1.0,
    2.0,
    -1.0,
    1.0,
    -1.0,
    1.0,
    -1.0,
)

INSUFFICIENT_CHALLENGER_HISTORY = (
    2.0,
    2.0,
    1.0,
    2.0,
    1.0,
    1.0,
    -0.5,
    1.0,
    -0.5,
)

FLAT_HISTORY = (
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
)


def _summary(pnls):
    closed_trades = [
        {
            "realized_pnl_usd": float(pnl),
        }
        for pnl in pnls
    ]

    base = {
        "closed_trades": closed_trades,
    }

    metrics = calculate_experiment_metrics(
        base
    )

    return {
        "closed_trades": closed_trades,
        "total_pnl": metrics[
            "total_pnl_usd"
        ],
        "win_rate": metrics[
            "win_rate"
        ],
        "profit_factor": metrics[
            "profit_factor"
        ],
    }


def _run_scenario(
    champion_pnls,
    challenger_pnls,
    *,
    observations=100,
    frozen=True,
    drain_complete=True,
):
    champion_summary = _summary(
        champion_pnls
    )

    challenger_summary = _summary(
        challenger_pnls
    )

    comparison = (
        compare_final_test_performance(
            champion_summary,
            challenger_summary,
        )
    )

    evidence_requirements = (
        assess_experiment_evidence_requirements(
            observations=observations,
            observation_sample_frozen=frozen,
            drain_complete=drain_complete,
            champion_summary=champion_summary,
            challenger_summary=challenger_summary,
        )
    )

    rejection_rules = (
        evaluate_experiment_rejection_rules(
            comparison=comparison,
            evidence_requirements=(
                evidence_requirements
            ),
        )
    )

    decision = (
        evaluate_final_experiment_decision(
            comparison=comparison,
            evidence_requirements=(
                evidence_requirements
            ),
            rejection_rules=rejection_rules,
        )
    )

    return {
        "champion_summary": champion_summary,
        "challenger_summary": challenger_summary,
        "comparison": comparison,
        "evidence_requirements": (
            evidence_requirements
        ),
        "rejection_rules": rejection_rules,
        "decision": decision,
    }


def test_historical_clear_challenger_improvement_is_accepted():
    result = _run_scenario(
        ACCEPTED_CHAMPION_HISTORY,
        ACCEPTED_CHALLENGER_HISTORY,
    )

    comparison = result["comparison"]
    requirements = result[
        "evidence_requirements"
    ]
    rejection = result[
        "rejection_rules"
    ]
    decision = result["decision"]

    assert (
        comparison[
            "challenger_beats_champion"
        ]
        is True
    )

    assert requirements["ready"] is True

    assert rejection["evaluated"] is True

    assert (
        rejection["automatic_rejection"]
        is False
    )

    assert decision["decision_ready"] is True

    assert (
        decision["decision"]
        == DECISION_ACCEPTED
    )

    assert (
        decision[
            "automatic_promotion_allowed"
        ]
        is False
    )


def test_historical_risk_regression_vetoes_apparent_win():
    result = _run_scenario(
        RISK_CHAMPION_HISTORY,
        RISK_CHALLENGER_HISTORY,
    )

    comparison = result["comparison"]
    rejection = result[
        "rejection_rules"
    ]
    decision = result["decision"]

    # Challenger improves win rate and profit
    # factor, so the normal 2-of-3 comparison
    # sees an apparent win.
    assert (
        comparison[
            "challenger_beats_champion"
        ]
        is True
    )

    # But total realized P&L is worse and
    # drawdown is higher. The automatic
    # rejection layer must veto acceptance.
    assert rejection["evaluated"] is True

    assert (
        rejection["automatic_rejection"]
        is True
    )

    assert decision["decision_ready"] is True

    assert (
        decision["decision"]
        == DECISION_REJECTED
    )

    assert (
        decision[
            "automatic_promotion_allowed"
        ]
        is False
    )


def test_historical_insufficient_sample_stays_pending():
    result = _run_scenario(
        INSUFFICIENT_CHAMPION_HISTORY,
        INSUFFICIENT_CHALLENGER_HISTORY,
        observations=99,
    )

    requirements = result[
        "evidence_requirements"
    ]
    rejection = result[
        "rejection_rules"
    ]
    decision = result["decision"]

    assert requirements["ready"] is False

    assert (
        "minimum_observations_not_met"
        in requirements["blocking_reasons"]
    )

    assert (
        "insufficient_champion_closed_trades"
        in requirements["blocking_reasons"]
    )

    assert (
        "insufficient_challenger_closed_trades"
        in requirements["blocking_reasons"]
    )

    assert rejection["evaluated"] is False

    assert (
        rejection["automatic_rejection"]
        is False
    )

    assert decision["decision_ready"] is False

    assert (
        decision["decision"]
        == DECISION_PENDING
    )

    assert (
        decision[
            "automatic_promotion_allowed"
        ]
        is False
    )


def test_historical_unfrozen_sample_stays_pending():
    result = _run_scenario(
        ACCEPTED_CHAMPION_HISTORY,
        ACCEPTED_CHALLENGER_HISTORY,
        frozen=False,
    )

    requirements = result[
        "evidence_requirements"
    ]
    decision = result["decision"]

    assert requirements["ready"] is False

    assert (
        "observation_sample_not_frozen"
        in requirements["blocking_reasons"]
    )

    assert decision["decision_ready"] is False

    assert (
        decision["decision"]
        == DECISION_PENDING
    )


def test_historical_incomplete_drain_stays_pending():
    result = _run_scenario(
        ACCEPTED_CHAMPION_HISTORY,
        ACCEPTED_CHALLENGER_HISTORY,
        drain_complete=False,
    )

    requirements = result[
        "evidence_requirements"
    ]
    decision = result["decision"]

    assert requirements["ready"] is False

    assert (
        "drain_not_complete"
        in requirements["blocking_reasons"]
    )

    assert decision["decision_ready"] is False

    assert (
        decision["decision"]
        == DECISION_PENDING
    )


def test_historical_flat_performance_is_not_accepted():
    result = _run_scenario(
        FLAT_HISTORY,
        FLAT_HISTORY,
    )

    comparison = result["comparison"]
    requirements = result[
        "evidence_requirements"
    ]
    decision = result["decision"]

    assert requirements["ready"] is True

    assert (
        comparison[
            "challenger_beats_champion"
        ]
        is False
    )

    assert decision["decision_ready"] is True

    assert (
        decision["decision"]
        == DECISION_REJECTED
    )

    assert (
        decision[
            "automatic_promotion_allowed"
        ]
        is False
    )


def test_historical_boundary_sample_is_evaluation_ready():
    result = _run_scenario(
        ACCEPTED_CHAMPION_HISTORY,
        ACCEPTED_CHALLENGER_HISTORY,
        observations=100,
    )

    requirements = result[
        "evidence_requirements"
    ]

    assert requirements["ready"] is True

    assert (
        requirements[
            "champion_closed_trades"
        ]
        == 10
    )

    assert (
        requirements[
            "challenger_closed_trades"
        ]
        == 10
    )

    assert (
        requirements["blocking_reasons"]
        == []
    )


def test_historical_scenario_replay_is_deterministic():
    first = _run_scenario(
        ACCEPTED_CHAMPION_HISTORY,
        ACCEPTED_CHALLENGER_HISTORY,
    )

    second = _run_scenario(
        ACCEPTED_CHAMPION_HISTORY,
        ACCEPTED_CHALLENGER_HISTORY,
    )

    assert first == second


def test_historical_risk_scenario_replay_is_deterministic():
    first = _run_scenario(
        RISK_CHAMPION_HISTORY,
        RISK_CHALLENGER_HISTORY,
    )

    second = _run_scenario(
        RISK_CHAMPION_HISTORY,
        RISK_CHALLENGER_HISTORY,
    )

    assert first == second


def test_every_historical_final_path_disables_auto_promotion():
    accepted = _run_scenario(
        ACCEPTED_CHAMPION_HISTORY,
        ACCEPTED_CHALLENGER_HISTORY,
    )

    rejected = _run_scenario(
        RISK_CHAMPION_HISTORY,
        RISK_CHALLENGER_HISTORY,
    )

    pending = _run_scenario(
        INSUFFICIENT_CHAMPION_HISTORY,
        INSUFFICIENT_CHALLENGER_HISTORY,
        observations=99,
    )

    for result in (
        accepted,
        rejected,
        pending,
    ):
        assert (
            result["decision"][
                "automatic_promotion_allowed"
            ]
            is False
        )