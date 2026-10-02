from python import phase22_winrate_intelligence as p22


def test_attach_features_loads_market_state_once(monkeypatch):
    snapshots = {
        "token-a": [
            {
                "observed_at": "2026-10-02T11:00:00+00:00",
                "price": 1.0,
                "liquidity_usd": 10000.0,
                "volume_24h_usd": 20000.0,
                "buys_24h": 100,
                "sells_24h": 50,
            },
            {
                "observed_at": "2026-10-02T11:01:00+00:00",
                "price": 1.1,
                "liquidity_usd": 11000.0,
                "volume_24h_usd": 22000.0,
                "buys_24h": 110,
                "sells_24h": 55,
            },
        ],
        "token-b": [
            {
                "observed_at": "2026-10-02T11:01:00+00:00",
                "price": 2.0,
                "liquidity_usd": 20000.0,
                "volume_24h_usd": 40000.0,
                "buys_24h": 80,
                "sells_24h": 40,
            }
        ],
    }
    calls = {"count": 0}

    def fake_load_market_state(path):
        calls["count"] += 1
        return {"tokens": snapshots}

    monkeypatch.setattr(p22, "load_market_state", fake_load_market_state)

    tokens = [{"address": "token-a"}, {"address": "token-b"}]
    attached = p22.attach_features_to_tokens(tokens, market_path="ignored.json")

    assert attached == 2
    assert calls["count"] == 1
    assert tokens[0]["phase22_features"]["price_change_since_last_pct"] == 10.000000000000009
    assert tokens[1]["phase22_features"]["price_change_since_last_pct"] is None
