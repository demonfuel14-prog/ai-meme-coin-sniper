import pytest

from python.experiment_contract import (
    DECISION_ACCEPTED,
    DECISION_PENDING,
    DECISION_REJECTED,
)
from python.experiment_decision import (
    evaluate_final_experiment_decision,
)
from python.experiment_evidence import (
    calculate_experiment_evidence,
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


def _summary(pnls):
    return {
        "closed_trades": [
            {
                "realized_pnl_usd": float(pnl),
            }
            for pnl in pnls
        ],
    }


def _decision_comparison(passed):
    return {
        "challenger_beats_champion": passed,
        "improvements": 2 if passed else 1,
        "required_improvements": 2,
    }


def _ready_requirements():
    return {
        "ready": True,
        "blocking_reasons": [],
    }


def _decision_rejection_rules(
    *,
    automatic=False,
):
    return {
        "evaluated": True,
        "automatic_rejection": automatic,
        "evidence_ready": True,
        "reasons": (
            ["risk_return_regression"]
            if automatic
            else []
        ),
        "rejection_reasons": (
            ["risk_return_regression"]
            if automatic
            else []
        ),
    }


def _rejection_comparison(
    *,
    champion_pnl,
    challenger_pnl,
    champion_drawdown,
    challenger_drawdown,
    interval_available=False,
    lower=None,
    upper=None,
):
    return {
        "performance_metrics": {
            "champion": {
                "trade_count": 10,
                "total_pnl_usd": champion_pnl,
                "win_rate": 50.0,
                "profit_factor": 1.5,
                "max_drawdown_usd": champion_drawdown,
            },
            "challenger": {
                "trade_count": 10,
                "total_pnl_usd": challenger_pnl,
                "win_rate": 50.0,
                "profit_factor": 1.5,
                "max_drawdown_usd": challenger_drawdown,
            },
        },
        "statistical_evidence": {
            "mean_pnl_confidence_interval": {
                "available": interval_available,
                "standard_error_usd": (
                    1.0
                    if interval_available
                    else None
                ),
                "lower_usd": lower,
                "upper_usd": upper,
                "excludes_zero": bool(
                    interval_available
                    and lower is not None
                    and upper is not None
                    and (
                        lower > 0.0
                        or upper < 0.0
                    )
                ),
            },
        },
    }


def test_step17_metrics_exact_mixed_trade_math():
    metrics = calculate_experiment_metrics(
        _summary(
            [
                10.0,
                -4.0,
                6.0,
                -8.0,
                3.0,
            ]
        )
    )

    assert metrics["trade_count"] == 5
    assert metrics["winning_trades"] == 3
    assert metrics["losing_trades"] == 2

    assert metrics["total_pnl_usd"] == pytest.approx(
        7.0
    )

    assert metrics["win_rate"] == pytest.approx(
        60.0
    )

    assert metrics["gross_profit_usd"] == pytest.approx(
        19.0
    )

    assert metrics["gross_loss_usd"] == pytest.approx(
        12.0
    )

    assert metrics["profit_factor"] == pytest.approx(
        19.0 / 12.0
    )

    assert metrics["max_drawdown_usd"] == pytest.approx(
        8.0
    )


def test_step17_drawdown_uses_zero_equity_baseline():
    metrics = calculate_experiment_metrics(
        _summary(
            [
                -5.0,
                2.0,
                -4.0,
            ]
        )
    )

    assert metrics["total_pnl_usd"] == pytest.approx(
        -7.0
    )

    assert metrics["max_drawdown_usd"] == pytest.approx(
        7.0
    )


def test_step17_statistical_interval_tracks_mean_difference():
    champion = _summary(
        [
            -2.0,
            -1.0,
            0.0,
            1.0,
            2.0,
            -2.0,
            -1.0,
            0.0,
            1.0,
            2.0,
        ]
    )

    challenger = _summary(
        [
            1.0,
            2.0,
            3.0,
            4.0,
            5.0,
            1.0,
            2.0,
            3.0,
            4.0,
            5.0,
        ]
    )

    evidence = calculate_experiment_evidence(
        champion,
        challenger,
    )

    interval = evidence[
        "mean_pnl_confidence_interval"
    ]

    assert interval["available"] is True

    lower = interval["lower_usd"]
    upper = interval["upper_usd"]

    assert lower < upper

    midpoint = (
        lower + upper
    ) / 2.0

    assert midpoint == pytest.approx(
        3.0
    )


def test_step17_statistical_interval_requires_sample_size():
    evidence = calculate_experiment_evidence(
        _summary([1.0]),
        _summary([2.0]),
    )

    interval = evidence[
        "mean_pnl_confidence_interval"
    ]

    assert interval["available"] is False


def test_step17_exact_minimum_evidence_is_ready():
    champion = _summary(
        [
            1.0,
            -1.0,
            2.0,
            -2.0,
            3.0,
            -3.0,
            4.0,
            -4.0,
            5.0,
            -5.0,
        ]
    )

    challenger = _summary(
        [
            2.0,
            -0.5,
            3.0,
            -1.5,
            4.0,
            -2.5,
            5.0,
            -3.5,
            6.0,
            -4.5,
        ]
    )

    result = assess_experiment_evidence_requirements(
        observations=100,
        observation_sample_frozen=True,
        drain_complete=True,
        champion_summary=champion,
        challenger_summary=challenger,
    )

    assert result["ready"] is True
    assert result["blocking_reasons"] == []
    assert result["champion_closed_trades"] == 10
    assert result["challenger_closed_trades"] == 10


def test_step17_below_minimum_evidence_fails_closed():
    result = assess_experiment_evidence_requirements(
        observations=99,
        observation_sample_frozen=True,
        drain_complete=True,
        champion_summary=_summary(
            [
                1.0,
                -1.0,
                2.0,
                -2.0,
                3.0,
                -3.0,
                4.0,
                -4.0,
                5.0,
            ]
        ),
        challenger_summary=_summary(
            [
                2.0,
                -1.0,
                3.0,
                -2.0,
                4.0,
                -3.0,
                5.0,
                -4.0,
                6.0,
            ]
        ),
    )

    assert result["ready"] is False

    assert (
        "minimum_observations_not_met"
        in result["blocking_reasons"]
    )

    assert (
        "insufficient_champion_closed_trades"
        in result["blocking_reasons"]
    )

    assert (
        "insufficient_challenger_closed_trades"
        in result["blocking_reasons"]
    )


def test_step17_statistical_regression_auto_rejects():
    result = evaluate_experiment_rejection_rules(
        comparison=_rejection_comparison(
            champion_pnl=10.0,
            challenger_pnl=9.0,
            champion_drawdown=5.0,
            challenger_drawdown=5.0,
            interval_available=True,
            lower=-5.0,
            upper=-1.0,
        ),
        evidence_requirements=_ready_requirements(),
    )

    assert result["evaluated"] is True
    assert result["automatic_rejection"] is True


def test_step17_negative_pnl_regression_auto_rejects():
    result = evaluate_experiment_rejection_rules(
        comparison=_rejection_comparison(
            champion_pnl=5.0,
            challenger_pnl=-1.0,
            champion_drawdown=5.0,
            challenger_drawdown=5.0,
        ),
        evidence_requirements=_ready_requirements(),
    )

    assert result["evaluated"] is True
    assert result["automatic_rejection"] is True


def test_step17_risk_return_regression_auto_rejects():
    result = evaluate_experiment_rejection_rules(
        comparison=_rejection_comparison(
            champion_pnl=10.0,
            challenger_pnl=9.0,
            champion_drawdown=5.0,
            challenger_drawdown=6.0,
        ),
        evidence_requirements=_ready_requirements(),
    )

    assert result["evaluated"] is True
    assert result["automatic_rejection"] is True


def test_step17_clean_comparison_win_is_accepted():
    result = evaluate_final_experiment_decision(
        comparison=_decision_comparison(True),
        evidence_requirements=_ready_requirements(),
        rejection_rules=_decision_rejection_rules(),
    )

    assert result["decision_ready"] is True
    assert result["decision"] == DECISION_ACCEPTED
    assert result["comparison_passed"] is True

    assert (
        result["automatic_promotion_allowed"]
        is False
    )


def test_step17_failed_comparison_is_rejected():
    result = evaluate_final_experiment_decision(
        comparison=_decision_comparison(False),
        evidence_requirements=_ready_requirements(),
        rejection_rules=_decision_rejection_rules(),
    )

    assert result["decision_ready"] is True
    assert result["decision"] == DECISION_REJECTED
    assert result["comparison_passed"] is False

    assert (
        result["automatic_promotion_allowed"]
        is False
    )


def test_step17_automatic_rejection_vetoes_win():
    result = evaluate_final_experiment_decision(
        comparison=_decision_comparison(True),
        evidence_requirements=_ready_requirements(),
        rejection_rules=_decision_rejection_rules(
            automatic=True,
        ),
    )

    assert result["decision_ready"] is True
    assert result["decision"] == DECISION_REJECTED
    assert result["automatic_rejection"] is True

    assert (
        result["automatic_promotion_allowed"]
        is False
    )


def test_step17_invalid_comparison_fails_closed():
    result = evaluate_final_experiment_decision(
        comparison={
            "improvements": 2,
            "required_improvements": 2,
        },
        evidence_requirements=_ready_requirements(),
        rejection_rules=_decision_rejection_rules(),
    )

    assert result["decision_ready"] is False
    assert result["decision"] == DECISION_PENDING

    assert (
        result["automatic_promotion_allowed"]
        is False
    )