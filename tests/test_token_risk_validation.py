from python.token_risk_validation import evaluate_protected_token_risk


def row(timestamp):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1,
        "liquidity_usd": 50000,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_protected_split_is_chronological():
    result = evaluate_protected_token_risk([
        row("2026-01-01T00:00:00Z"),
        row("2026-01-01T00:01:00Z"),
        row("2026-01-01T00:02:00Z"),
        row("2026-01-01T00:03:00Z"),
    ])

    assert all(
        item.timestamp < result.validation_first_timestamp
        for item in result.train_assessments
    )

    assert all(
        item.timestamp >= result.validation_first_timestamp
        for item in result.validation_assessments
    )


def test_split_is_deterministic():
    rows = [
        row("2026-01-01T00:00:00Z"),
        row("2026-01-01T00:01:00Z"),
        row("2026-01-01T00:02:00Z"),
    ]

    assert (
        evaluate_protected_token_risk(rows)
        == evaluate_protected_token_risk(rows)
    )
