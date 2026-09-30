from python.historical_data_failure_stress import (
    audit_historical_rows,
)


def test_data_stress_detects_duplicate_and_ordering():
    rows = [
        {
            "timestamp": "2026-01-02T00:00:00Z",
            "address": "b",
            "price": 1,
            "liquidity_usd": 100,
        },
        {
            "timestamp": "2026-01-01T00:00:00Z",
            "address": "a",
            "price": 1,
            "liquidity_usd": 100,
        },
        {
            "timestamp": "2026-01-01T00:00:00Z",
            "address": "a",
            "price": 1,
            "liquidity_usd": 100,
        },
    ]

    report = audit_historical_rows(
        rows
    )

    assert report.duplicate_rows == 1
    assert report.out_of_order_rows >= 1
    assert report.clean is False
