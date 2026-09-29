from python.experiment_rejection_rules import (
    EXPERIMENT_REJECTION_RULES_VERSION,
    evaluate_experiment_rejection_rules,
)


def _comparison(
    *,
    champion_pnl=10.0,
    challenger_pnl=12.0,
    champion_drawdown=5.0,
    challenger_drawdown=4.0,
    interval_available=True,
    interval_upper=5.0,
):
    return {
        "statistical_evidence": {
            "mean_pnl_confidence_interval": {
                "available": interval_available,
                "upper_usd": interval_upper,
            }
        },
        "performance_metrics": {
            "champion": {
                "total_pnl_usd": champion_pnl,
                "max_drawdown_usd": champion_drawdown,
            },
            "challenger": {
                "total_pnl_usd": challenger_pnl,
                "max_drawdown_usd": challenger_drawdown,
            },
        },
    }


def _requirements(ready=True):
    return {
        "ready": ready,
    }


def test_rejection_rules_contract():
    assert (
        EXPERIMENT_REJECTION_RULES_VERSION
        == "experiment_rejection_rules_v1"
    )


def test_good_challenger_is_not_automatically_rejected():
    result = evaluate_experiment_rejection_rules(
        comparison=_comparison(),
        evidence_requirements=_requirements(),
    )

    assert result["evaluated"] is True
    assert result["automatic_rejection"] is False
    assert result["rejection_reasons"] == []


def test_insufficient_evidence_is_not_a_rejection():
    result = evaluate_experiment_rejection_rules(
        comparison=_comparison(),
        evidence_requirements=_requirements(
            ready=False
        ),
    )

    assert result["evaluated"] is False
    assert result["automatic_rejection"] is False
    assert result["evidence_ready"] is False
    assert result["rejection_reasons"] == []


def test_statistically_supported_regression_rejects():
    result = evaluate_experiment_rejection_rules(
        comparison=_comparison(
            interval_upper=-1.0,
        ),
        evidence_requirements=_requirements(),
    )

    assert result["automatic_rejection"] is True

    assert (
        "statistically_supported_mean_pnl_regression"
        in result["rejection_reasons"]
    )


def test_interval_touching_zero_does_not_reject():
    result = evaluate_experiment_rejection_rules(
        comparison=_comparison(
            interval_upper=0.0,
        ),
        evidence_requirements=_requirements(),
    )

    assert result["automatic_rejection"] is False


def test_negative_pnl_regression_rejects():
    result = evaluate_experiment_rejection_rules(
        comparison=_comparison(
            champion_pnl=5.0,
            challenger_pnl=-1.0,
        ),
        evidence_requirements=_requirements(),
    )

    assert result["automatic_rejection"] is True

    assert (
        "negative_pnl_regression"
        in result["rejection_reasons"]
    )


def test_both_negative_does_not_trigger_absolute_regression():
    result = evaluate_experiment_rejection_rules(
        comparison=_comparison(
            champion_pnl=-10.0,
            challenger_pnl=-5.0,
        ),
        evidence_requirements=_requirements(),
    )

    assert (
        "negative_pnl_regression"
        not in result["rejection_reasons"]
    )


def test_risk_return_regression_rejects():
    result = evaluate_experiment_rejection_rules(
        comparison=_comparison(
            champion_pnl=10.0,
            challenger_pnl=8.0,
            champion_drawdown=5.0,
            challenger_drawdown=7.0,
        ),
        evidence_requirements=_requirements(),
    )

    assert result["automatic_rejection"] is True

    assert (
        "risk_return_regression"
        in result["rejection_reasons"]
    )


def test_higher_drawdown_alone_does_not_reject():
    result = evaluate_experiment_rejection_rules(
        comparison=_comparison(
            champion_pnl=10.0,
            challenger_pnl=15.0,
            champion_drawdown=5.0,
            challenger_drawdown=7.0,
        ),
        evidence_requirements=_requirements(),
    )

    assert result["automatic_rejection"] is False


def test_all_rejection_reasons_are_reported():
    result = evaluate_experiment_rejection_rules(
        comparison=_comparison(
            champion_pnl=10.0,
            challenger_pnl=-5.0,
            champion_drawdown=4.0,
            challenger_drawdown=8.0,
            interval_upper=-2.0,
        ),
        evidence_requirements=_requirements(),
    )

    assert result["automatic_rejection"] is True

    assert result["rejection_reasons"] == [
        "statistically_supported_mean_pnl_regression",
        "negative_pnl_regression",
        "risk_return_regression",
    ]
