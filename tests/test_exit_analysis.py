from python.exit_analysis import (
    EXIT_ANALYSIS_VERSION,
    STOP_LOSS_REASON,
    TAKE_PROFIT_REASON,
    analyze_exit_performance,
    summarize_exit_reason,
)


def _row(
    reason,
    pnl,
    pnl_pct,
):
    if pnl > 0:
        outcome = "win"
    elif pnl < 0:
        outcome = "loss"
    else:
        outcome = "breakeven"

    return {
        "labels": {
            "exit_reason": reason,
            "realized_pnl_usd": pnl,
            "realized_pnl_pct": pnl_pct,
            "outcome": outcome,
        }
    }


def test_stop_loss_summary():
    rows = [
        _row(STOP_LOSS_REASON, -10, -10),
        _row(STOP_LOSS_REASON, -8, -8),
    ]

    result = summarize_exit_reason(
        rows,
        STOP_LOSS_REASON,
    )

    assert result["trades"] == 2
    assert result["losers"] == 2
    assert result["winners"] == 0
    assert result["total_pnl_usd"] == -18
    assert result["average_pnl_usd"] == -9
    assert result["median_pnl_usd"] == -9
    assert result["win_rate_pct"] == 0


def test_take_profit_summary():
    rows = [
        _row(TAKE_PROFIT_REASON, 20, 20),
        _row(TAKE_PROFIT_REASON, 10, 10),
    ]

    result = summarize_exit_reason(
        rows,
        TAKE_PROFIT_REASON,
    )

    assert result["trades"] == 2
    assert result["winners"] == 2
    assert result["losers"] == 0
    assert result["total_pnl_usd"] == 30
    assert result["average_pnl_usd"] == 15
    assert result["average_pnl_pct"] == 15
    assert result["win_rate_pct"] == 100


def test_profit_factor_uses_gross_profit_and_loss():
    rows = [
        _row("mixed", 20, 20),
        _row("mixed", -10, -10),
        _row("mixed", 5, 5),
        _row("mixed", -5, -5),
    ]

    result = summarize_exit_reason(
        rows,
        "mixed",
    )

    assert result["gross_profit_usd"] == 25
    assert result["gross_loss_usd"] == 15
    assert result["profit_factor"] == 25 / 15


def test_unknown_exit_reason_is_preserved():
    dataset = {
        "rows": [
            _row(None, -5, -5),
            _row(STOP_LOSS_REASON, -10, -10),
        ]
    }

    result = analyze_exit_performance(
        dataset
    )

    assert result["rows_analyzed"] == 2
    assert result["known_reason_trades"] == 1
    assert result["unknown_reason_trades"] == 1
    assert (
        result["exit_reasons"]["unknown"]["trades"]
        == 1
    )


def test_take_profit_vs_stop_loss_comparison():
    dataset = {
        "rows": [
            _row(STOP_LOSS_REASON, -10, -10),
            _row(STOP_LOSS_REASON, -8, -8),
            _row(TAKE_PROFIT_REASON, 20, 20),
            _row(TAKE_PROFIT_REASON, 10, 10),
        ]
    }

    result = analyze_exit_performance(
        dataset
    )

    comparison = result[
        "take_profit_minus_stop_loss"
    ]

    assert comparison["average_pnl_usd"] == 24
    assert comparison["average_pnl_pct"] == 24


def test_multiple_exit_reasons_are_not_merged():
    dataset = {
        "rows": [
            _row(STOP_LOSS_REASON, -10, -10),
            _row(TAKE_PROFIT_REASON, 20, 20),
            _row("manual test exit", 5, 5),
        ]
    }

    result = analyze_exit_performance(
        dataset
    )

    assert len(result["exit_reasons"]) == 3
    assert (
        result["exit_reasons"][
            "manual test exit"
        ]["trades"]
        == 1
    )


def test_empty_dataset_is_safe():
    result = analyze_exit_performance(
        {"rows": []}
    )

    assert (
        result["analysis_version"]
        == EXIT_ANALYSIS_VERSION
    )
    assert result["rows_analyzed"] == 0
    assert result["known_reason_trades"] == 0
    assert result["unknown_reason_trades"] == 0
    assert result["stop_loss"]["trades"] == 0
    assert result["take_profit"]["trades"] == 0
    assert (
        result[
            "take_profit_minus_stop_loss"
        ]["average_pnl_usd"]
        is None
    )
