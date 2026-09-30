import pytest

from python.multi_token_chronological_replay import (
    MultiTokenChronologicalReplay,
    MultiTokenReplayError,
)


def row(address, timestamp, price=1.0):
    return {
        "timestamp": timestamp,
        "address": address,
        "name": address,
        "symbol": address.upper(),
        "price": price,
        "liquidity_usd": 50000.0,
        "volume_24h_usd": 60000.0,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_rows_are_globally_chronological():
    replay = MultiTokenChronologicalReplay([
        row("b", "2026-01-01T00:02:00Z"),
        row("a", "2026-01-01T00:00:00Z"),
        row("b", "2026-01-01T00:01:00Z"),
    ])

    assert [
        event.timestamp
        for event in replay
    ] == [
        "2026-01-01T00:00:00Z",
        "2026-01-01T00:01:00Z",
        "2026-01-01T00:02:00Z",
    ]


def test_same_timestamp_different_tokens_is_allowed_and_deterministic():
    replay = MultiTokenChronologicalReplay([
        row("b", "2026-01-01T00:00:00Z"),
        row("a", "2026-01-01T00:00:00Z"),
    ])

    assert [event.address for event in replay] == ["a", "b"]


def test_duplicate_token_timestamp_fails_closed():
    with pytest.raises(MultiTokenReplayError):
        MultiTokenChronologicalReplay([
            row("a", "2026-01-01T00:00:00Z"),
            row("a", "2026-01-01T00:00:00Z"),
        ])