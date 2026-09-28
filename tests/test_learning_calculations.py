from copy import deepcopy

import pytest

from python.learning import (
    analyze_buy_sell_ratio_buckets,
    analyze_liquidity_buckets,
    analyze_profit_loss,
    analyze_score_buckets,
    analyze_trade_history,
    analyze_transaction_buckets,
    analyze_volume_buckets,
    calculate_performance,
    compare_entry_conditions,
    generate_learning_report,
)


def _trade(
    *,
    pnl=0,
    liquidity=0,
    volume=0,
    buys=0,
    sells=0,
    transactions=0,
    score=0,
):
    return {
        "realized_pnl_usd": pnl,
        "liquidity_at_entry": liquidity,
        "volume_at_entry": volume,
        "buys_at_entry": buys,
        "sells_at_entry": sells,
        "transactions_at_entry": transactions,
        "score_at_entry": score,
    }


def _bucket_counts(result):
    return {
        name: values["trades"]
        for name, values in result.items()
    }


def test_analyze_trade_history_empty_dataset():
    assert analyze_trade_history([]) == {
        "total_trades": 0,
        "wins": 0,
        "losses": 0,
        "win_rate": 0.0,
    }


def test_analyze_trade_history_counts_breakeven_in_denominator():
    result = analyze_trade_history(
        [
            _trade(pnl=10),
            _trade(pnl=-5),
            _trade(pnl=0),
        ]
    )

    assert result["total_trades"] == 3
    assert result["wins"] == 1
    assert result["losses"] == 1
    assert result["win_rate"] == pytest.approx(100 / 3)


def test_calculate_performance_mixed_outcomes():
    result = calculate_performance(
        [
            _trade(pnl=10),
            _trade(pnl=20),
            _trade(pnl=-5),
            _trade(pnl=-15),
            _trade(pnl=0),
        ]
    )

    assert result == pytest.approx(
        {
            "average_win": 15.0,
            "average_loss": -10.0,
            "profit_factor": 1.5,
        }
    )


def test_calculate_performance_without_losses_is_safe():
    result = calculate_performance(
        [
            _trade(pnl=5),
            _trade(pnl=10),
        ]
    )

    assert result == pytest.approx(
        {
            "average_win": 7.5,
            "average_loss": 0.0,
            "profit_factor": 0.0,
        }
    )


def test_compare_entry_conditions_calculates_group_statistics():
    result = compare_entry_conditions(
        [
            _trade(
                pnl=10,
                liquidity=20_000,
                volume=100_000,
                buys=150,
                sells=100,
                transactions=250,
                score=70,
            ),
            _trade(
                pnl=20,
                liquidity=40_000,
                volume=300_000,
                buys=300,
                sells=200,
                transactions=750,
                score=80,
            ),
            _trade(
                pnl=-5,
                liquidity=10_000,
                volume=50_000,
                buys=120,
                sells=100,
                transactions=100,
                score=60,
            ),
            _trade(
                pnl=-15,
                liquidity=30_000,
                volume=150_000,
                buys=260,
                sells=200,
                transactions=300,
                score=50,
            ),
        ]
    )

    expected = {
        "winner_avg_liquidity": 30_000.0,
        "loser_avg_liquidity": 20_000.0,
        "winner_avg_volume": 200_000.0,
        "loser_avg_volume": 100_000.0,
        "winner_avg_buys": 225.0,
        "loser_avg_buys": 190.0,
        "winner_avg_sells": 150.0,
        "loser_avg_sells": 150.0,
        "winner_avg_transactions": 500.0,
        "loser_avg_transactions": 200.0,
        "winner_avg_score": 75.0,
        "loser_avg_score": 55.0,
        "winner_avg_buy_sell_ratio": 1.5,
        "loser_avg_buy_sell_ratio": 1.25,
        "winner_median_liquidity": 30_000.0,
        "loser_median_liquidity": 20_000.0,
        "winner_median_volume": 200_000.0,
        "loser_median_volume": 100_000.0,
        "winner_median_transactions": 500.0,
        "loser_median_transactions": 200.0,
        "winner_median_score": 75.0,
        "loser_median_score": 55.0,
        "winner_median_buys": 225.0,
        "loser_median_buys": 190.0,
        "winner_median_sells": 150.0,
        "loser_median_sells": 150.0,
        "winner_median_buy_sell_ratio": 1.5,
        "loser_median_buy_sell_ratio": 1.25,
    }

    assert result == pytest.approx(expected)


def test_compare_entry_conditions_empty_dataset_is_zeroed():
    result = compare_entry_conditions([])

    assert result
    assert set(result.values()) == {0.0}


def test_volume_bucket_boundaries():
    values = (
        99_999,
        100_000,
        249_999,
        250_000,
        499_999,
        500_000,
        999_999,
        1_000_000,
    )

    result = analyze_volume_buckets(
        [
            _trade(pnl=1, volume=value)
            for value in values
        ]
    )

    assert _bucket_counts(result) == {
        "under_100k": 1,
        "100k_to_250k": 2,
        "250k_to_500k": 2,
        "500k_to_1m": 2,
        "over_1m": 1,
    }


def test_liquidity_bucket_boundaries():
    values = (
        14_999,
        15_000,
        24_999,
        25_000,
        39_999,
        40_000,
        59_999,
        60_000,
    )

    result = analyze_liquidity_buckets(
        [
            _trade(pnl=1, liquidity=value)
            for value in values
        ]
    )

    assert _bucket_counts(result) == {
        "under_15k": 1,
        "15k_to_25k": 2,
        "25k_to_40k": 2,
        "40k_to_60k": 2,
        "over_60k": 1,
    }


def test_transaction_bucket_boundaries():
    values = (
        1_999,
        2_000,
        4_999,
        5_000,
        9_999,
        10_000,
        19_999,
        20_000,
    )

    result = analyze_transaction_buckets(
        [
            _trade(pnl=1, transactions=value)
            for value in values
        ]
    )

    assert _bucket_counts(result) == {
        "under_2k": 1,
        "2k_to_5k": 2,
        "5k_to_10k": 2,
        "10k_to_20k": 2,
        "over_20k": 1,
    }


def test_score_bucket_boundaries():
    values = (
        54,
        55,
        59,
        60,
        64,
        65,
        69,
        70,
    )

    result = analyze_score_buckets(
        [
            _trade(pnl=1, score=value)
            for value in values
        ]
    )

    assert _bucket_counts(result) == {
        "under_55": 1,
        "55_to_60": 2,
        "60_to_65": 2,
        "65_to_70": 2,
        "over_70": 1,
    }


def test_buy_sell_ratio_bucket_boundaries():
    pairs = (
        (119, 100),
        (120, 100),
        (129, 100),
        (130, 100),
        (139, 100),
        (140, 100),
        (159, 100),
        (160, 100),
    )

    result = analyze_buy_sell_ratio_buckets(
        [
            _trade(
                pnl=1,
                buys=buys,
                sells=sells,
            )
            for buys, sells in pairs
        ]
    )

    assert _bucket_counts(result) == {
        "1.10_to_1.20": 1,
        "1.20_to_1.30": 2,
        "1.30_to_1.40": 2,
        "1.40_to_1.60": 2,
        "over_1.60": 1,
    }


def test_bucket_win_rate_counts_breakeven_in_denominator():
    result = analyze_volume_buckets(
        [
            _trade(pnl=10, volume=50_000),
            _trade(pnl=-5, volume=50_000),
            _trade(pnl=0, volume=50_000),
        ]
    )

    bucket = result["under_100k"]

    assert bucket["trades"] == 3
    assert bucket["win_rate"] == pytest.approx(100 / 3)


def test_analyze_profit_loss_mixed_outcomes():
    result = analyze_profit_loss(
        [
            _trade(pnl=10),
            _trade(pnl=20),
            _trade(pnl=-5),
            _trade(pnl=-15),
            _trade(pnl=0),
        ]
    )

    assert result == pytest.approx(
        {
            "total_pnl": 10.0,
            "average_pnl": 2.0,
            "average_win": 15.0,
            "average_loss": -10.0,
            "win_rate": 40.0,
            "profit_factor": 1.5,
        }
    )


def test_analyze_profit_loss_empty_dataset():
    assert analyze_profit_loss([]) == {
        "total_pnl": 0.0,
        "average_pnl": 0.0,
        "average_win": 0.0,
        "average_loss": 0.0,
        "win_rate": 0.0,
        "profit_factor": 0.0,
    }


def test_generate_learning_report_aggregates_calculations():
    trades = [
        _trade(
            pnl=10,
            liquidity=20_000,
            volume=100_000,
            buys=150,
            sells=100,
            transactions=250,
            score=70,
        ),
        _trade(
            pnl=-5,
            liquidity=10_000,
            volume=50_000,
            buys=120,
            sells=100,
            transactions=100,
            score=60,
        ),
    ]

    result = generate_learning_report(trades)

    assert result["trades_analyzed"] == 2
    assert result["entry_comparison"] == compare_entry_conditions(trades)
    assert result["volume_buckets"] == analyze_volume_buckets(trades)
    assert result["liquidity_buckets"] == analyze_liquidity_buckets(trades)
    assert result["buy_sell_ratio_buckets"] == (
        analyze_buy_sell_ratio_buckets(trades)
    )
    assert result["transaction_buckets"] == (
        analyze_transaction_buckets(trades)
    )
    assert result["score_buckets"] == analyze_score_buckets(trades)
    assert result["profit_loss"] == analyze_profit_loss(trades)


def test_generate_learning_report_does_not_mutate_input():
    trades = [
        _trade(
            pnl=10,
            liquidity=20_000,
            volume=100_000,
            buys=150,
            sells=100,
            transactions=250,
            score=70,
        ),
        _trade(
            pnl=-5,
            liquidity=10_000,
            volume=50_000,
            buys=120,
            sells=100,
            transactions=100,
            score=60,
        ),
    ]

    before = deepcopy(trades)

    generate_learning_report(trades)

    assert trades == before
