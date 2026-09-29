"""Phase 4 restart/recovery and cross-layer integration tests.

This suite is intentionally test-only.

It verifies that the Challenger experiment calculation and decision layers
compose correctly and that the restart/recovery, queue, promotion-safety,
dashboard, and deterministic-scenario suites also succeed in fresh Python
processes.

No production runtime data is used.
No real-money execution is enabled.
No automatic Champion promotion is permitted.
"""

import os
from pathlib import Path
import subprocess
import sys

from python.challenger_testing import (
    compare_final_test_performance,
)
from python.experiment_contract import (
    AUTOMATIC_PROMOTION_ALLOWED,
    DECISION_ACCEPTED,
    DECISION_REJECTED,
    EXPERIMENT_CAN_MUTATE_CHAMPION,
    PROMOTION_STATUS_NOT_APPLICABLE,
    PROMOTION_STATUS_PENDING_MANUAL,
    REAL_MONEY_EXECUTION_ALLOWED,
    promotion_status_for_decision,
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


ROOT = Path(__file__).resolve().parents[1]


ACCEPT_CHAMPION = (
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

ACCEPT_CHALLENGER = (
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

REJECT_CHAMPION = (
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

REJECT_CHALLENGER = (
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


def _summary(pnls):
    closed_trades = [
        {
            "realized_pnl_usd": float(pnl),
        }
        for pnl in pnls
    ]

    metrics = calculate_experiment_metrics(
        {
            "closed_trades": closed_trades,
        }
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


def _run_cross_layer_scenario(
    champion_pnls,
    challenger_pnls,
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
            observations=100,
            observation_sample_frozen=True,
            drain_complete=True,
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


def _run_fresh_pytest(*test_paths):
    env = os.environ.copy()

    env["PYTHONDONTWRITEBYTECODE"] = "1"

    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        *test_paths,
    ]

    completed = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=120,
        check=False,
    )

    assert completed.returncode == 0, (
        "Fresh-process regression failed.\n\n"
        "STDOUT:\n"
        f"{completed.stdout}\n\n"
        "STDERR:\n"
        f"{completed.stderr}"
    )

    return completed


def test_full_cross_layer_acceptance_path():
    result = _run_cross_layer_scenario(
        ACCEPT_CHAMPION,
        ACCEPT_CHALLENGER,
    )

    assert (
        result["evidence_requirements"][
            "ready"
        ]
        is True
    )

    assert (
        result["rejection_rules"][
            "evaluated"
        ]
        is True
    )

    assert (
        result["rejection_rules"][
            "automatic_rejection"
        ]
        is False
    )

    assert (
        result["comparison"][
            "challenger_beats_champion"
        ]
        is True
    )

    decision = result["decision"]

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

    assert (
        promotion_status_for_decision(
            decision["decision"]
        )
        == PROMOTION_STATUS_PENDING_MANUAL
    )


def test_full_cross_layer_rejection_path():
    result = _run_cross_layer_scenario(
        REJECT_CHAMPION,
        REJECT_CHALLENGER,
    )

    assert (
        result["evidence_requirements"][
            "ready"
        ]
        is True
    )

    assert (
        result["rejection_rules"][
            "evaluated"
        ]
        is True
    )

    assert (
        result["rejection_rules"][
            "automatic_rejection"
        ]
        is True
    )

    decision = result["decision"]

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

    assert (
        promotion_status_for_decision(
            decision["decision"]
        )
        == PROMOTION_STATUS_NOT_APPLICABLE
    )


def test_cross_layer_scenarios_are_restart_deterministic():
    first_accept = _run_cross_layer_scenario(
        ACCEPT_CHAMPION,
        ACCEPT_CHALLENGER,
    )

    second_accept = _run_cross_layer_scenario(
        ACCEPT_CHAMPION,
        ACCEPT_CHALLENGER,
    )

    first_reject = _run_cross_layer_scenario(
        REJECT_CHAMPION,
        REJECT_CHALLENGER,
    )

    second_reject = _run_cross_layer_scenario(
        REJECT_CHAMPION,
        REJECT_CHALLENGER,
    )

    assert first_accept == second_accept
    assert first_reject == second_reject


def test_restart_and_queue_recovery_pass_in_fresh_process():
    completed = _run_fresh_pytest(
        "tests/test_challenger_restart_recovery.py",
        "tests/test_experiment_queue.py",
    )

    assert "passed" in completed.stdout


def test_decision_and_historical_layers_pass_in_fresh_process():
    completed = _run_fresh_pytest(
        "tests/test_experiment_calculations_and_decisions.py",
        "tests/test_experiment_decision.py",
        "tests/test_deterministic_historical_scenarios.py",
    )

    assert "passed" in completed.stdout


def test_promotion_and_dashboard_layers_pass_in_fresh_process():
    completed = _run_fresh_pytest(
        "tests/test_manual_promotion.py",
        "tests/test_experiment_dashboard.py",
    )

    assert "passed" in completed.stdout


def test_phase4_safety_boundaries_survive_cross_layer_pipeline():
    assert AUTOMATIC_PROMOTION_ALLOWED is False
    assert REAL_MONEY_EXECUTION_ALLOWED is False
    assert EXPERIMENT_CAN_MUTATE_CHAMPION is False

    accepted = _run_cross_layer_scenario(
        ACCEPT_CHAMPION,
        ACCEPT_CHALLENGER,
    )

    rejected = _run_cross_layer_scenario(
        REJECT_CHAMPION,
        REJECT_CHALLENGER,
    )

    assert (
        accepted["decision"][
            "automatic_promotion_allowed"
        ]
        is False
    )

    assert (
        rejected["decision"][
            "automatic_promotion_allowed"
        ]
        is False
    )