import pytest

from python.regime_annotated_replay import RegimeAnnotatedReplay


def row(timestamp, price):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": price,
        "liquidity_usd": 50000,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_every_event_has_regime_context():
    replay = RegimeAnnotatedReplay([
        row("2026-01-01T00:01:00Z", 101),
        row("2026-01-01T00:00:00Z", 100),
    ])

    events = list(replay)

    assert len(events) == 2
    assert events[0].timestamp == "2026-01-01T00:00:00Z"
    assert events[0].regime.timestamp == events[0].timestamp


def test_rows_remain_read_only():
    event = list(RegimeAnnotatedReplay([
        row("2026-01-01T00:00:00Z", 100),
    ]))[0]

    with pytest.raises(TypeError):
        event.row["price"] = 999
