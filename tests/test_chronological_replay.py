import pytest

from python.chronological_replay import (
    ChronologicalReplay,
    ChronologicalReplayError,
)


def row(timestamp, price=1.0):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": price,
        "liquidity_usd": 50000.0,
        "volume_24h_usd": 60000.0,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_replay_is_strictly_chronological():
    replay = ChronologicalReplay([
        row("2026-01-01T00:00:00Z"),
        row("2026-01-01T00:01:00Z", 1.1),
    ])
    assert [event.index for event in replay] == [0, 1]


def test_out_of_order_data_fails_closed():
    with pytest.raises(ChronologicalReplayError):
        ChronologicalReplay([
            row("2026-01-01T00:01:00Z"),
            row("2026-01-01T00:00:00Z"),
        ])


def test_duplicate_time_fails_closed():
    with pytest.raises(ChronologicalReplayError):
        ChronologicalReplay([
            row("2026-01-01T00:00:00Z"),
            row("2026-01-01T00:00:00Z"),
        ])


def test_missing_backtest_feature_fails_closed():
    value = row("2026-01-01T00:00:00Z")
    value["liquidity_usd"] = None
    with pytest.raises(ChronologicalReplayError):
        ChronologicalReplay([value])


def test_source_mutation_cannot_change_replay():
    source = [row("2026-01-01T00:00:00Z")]
    replay = ChronologicalReplay(source)
    source[0]["price"] = 999
    assert list(replay)[0].row["price"] == 1.0


def test_replayed_row_is_read_only():
    event = list(ChronologicalReplay([
        row("2026-01-01T00:00:00Z")
    ]))[0]

    with pytest.raises(TypeError):
        event.row["price"] = 2.0