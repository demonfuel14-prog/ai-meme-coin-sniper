import pytest

from python.experiment_metrics import (
    EXPERIMENT_METRICS_VERSION,
    calculate_experiment_metrics,
)

from python.challenger_testing import (
    compare_final_test_performance,
)

def test_experiment_metrics_mixed_outcomes():
    summary = {
        "closed_trades": [
            {"realized_pnl_usd": 10.0},
            {"realized_pnl_usd": -4.0},
            {"realized_pnl_usd": 6.0},
            {"realized_pnl_usd": -8.0},
            {"realized_pnl_usd": 3.0},
        ],
    }

    metrics = calculate_experiment_metrics(
        summary
    )

    assert metrics["metrics_version"] == (
        EXPERIMENT_METRICS_VERSION
    )
    assert metrics["trade_count"] == 5
    assert metrics["winning_trades"] == 3
    assert metrics["losing_trades"] == 2
    assert metrics["breakeven_trades"] == 0
    assert metrics["total_pnl_usd"] == pytest.approx(7.0)
    assert metrics["win_rate"] == pytest.approx(60.0)
    assert metrics["gross_profit_usd"] == pytest.approx(19.0)
    assert metrics["gross_loss_usd"] == pytest.approx(12.0)
    assert metrics["average_win_usd"] == pytest.approx(19.0 / 3.0)
    assert metrics["average_loss_usd"] == pytest.approx(-6.0)
    assert metrics["profit_factor"] == pytest.approx(19.0 / 12.0)
    assert metrics["max_drawdown_usd"] == pytest.approx(8.0)


def test_breakeven_trade_counts_in_win_rate_denominator():
    metrics = calculate_experiment_metrics(
        {
            "closed_trades": [
                {"realized_pnl_usd": 10.0},
                {"realized_pnl_usd": 0.0},
                {"realized_pnl_usd": -5.0},
            ],
        }
    )

    assert metrics["trade_count"] == 3
    assert metrics["winning_trades"] == 1
    assert metrics["losing_trades"] == 1
    assert metrics["breakeven_trades"] == 1
    assert metrics["win_rate"] == pytest.approx(
        100.0 / 3.0
    )


def test_max_drawdown_starts_from_initial_equity_peak():
    metrics = calculate_experiment_metrics(
        {
            "closed_trades": [
                {"realized_pnl_usd": -5.0},
                {"realized_pnl_usd": 2.0},
                {"realized_pnl_usd": -4.0},
            ],
        }
    )

    assert metrics["total_pnl_usd"] == pytest.approx(
        -7.0
    )
    assert metrics["max_drawdown_usd"] == pytest.approx(
        7.0
    )


def test_profit_factor_without_losses_is_safe():
    metrics = calculate_experiment_metrics(
        {
            "closed_trades": [
                {"realized_pnl_usd": 5.0},
                {"realized_pnl_usd": 10.0},
            ],
        }
    )

    assert metrics["gross_profit_usd"] == pytest.approx(
        15.0
    )
    assert metrics["gross_loss_usd"] == pytest.approx(
        0.0
    )
    assert metrics["profit_factor"] == pytest.approx(
        0.0
    )
    assert metrics["max_drawdown_usd"] == pytest.approx(
        0.0
    )


def test_empty_experiment_metrics_are_zeroed():
    metrics = calculate_experiment_metrics(
        {
            "closed_trades": [],
        }
    )

    assert metrics["trade_count"] == 0
    assert metrics["winning_trades"] == 0
    assert metrics["losing_trades"] == 0
    assert metrics["breakeven_trades"] == 0
    assert metrics["total_pnl_usd"] == 0.0
    assert metrics["win_rate"] == 0.0
    assert metrics["gross_profit_usd"] == 0.0
    assert metrics["gross_loss_usd"] == 0.0
    assert metrics["profit_factor"] == 0.0
    assert metrics["max_drawdown_usd"] == 0.0

def test_final_comparison_exposes_extended_metrics_without_changing_rule():
    champion_summary = {
        "total_pnl": 100.0,
        "win_rate": 50.0,
        "profit_factor": 1.5,
        "closed_trades": [
            {"realized_pnl_usd": 10.0},
            {"realized_pnl_usd": -5.0},
        ],
    }

    challenger_summary = {
        "total_pnl": 110.0,
        "win_rate": 40.0,
        "profit_factor": 1.0,
        "closed_trades": [
            {"realized_pnl_usd": 20.0},
            {"realized_pnl_usd": -4.0},
        ],
    }

    comparison = compare_final_test_performance(
        champion_summary,
        challenger_summary,
    )

    # Preserve the existing 2-of-3 decision rule.
    assert comparison["pnl_better"] is True
    assert comparison["win_rate_better"] is False
    assert comparison["profit_factor_better"] is False
    assert comparison["improvements"] == 1
    assert (
        comparison["challenger_beats_champion"]
        is False
    )

    champion_metrics = (
        comparison["performance_metrics"][
            "champion"
        ]
    )

    challenger_metrics = (
        comparison["performance_metrics"][
            "challenger"
        ]
    )

    assert champion_metrics[
        "total_pnl_usd"
    ] == pytest.approx(5.0)

    assert champion_metrics[
        "profit_factor"
    ] == pytest.approx(2.0)

    assert champion_metrics[
        "max_drawdown_usd"
    ] == pytest.approx(5.0)

    assert challenger_metrics[
        "total_pnl_usd"
    ] == pytest.approx(16.0)

    assert challenger_metrics[
        "profit_factor"
    ] == pytest.approx(5.0)

    assert challenger_metrics[
        "max_drawdown_usd"
    ] == pytest.approx(4.0)
