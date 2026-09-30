from python.turnover_activity_risk import detect_turnover_activity_risk


def row(volume=50000, liquidity=50000, buys=200, sells=50):
    return {
        "volume_24h_usd": volume,
        "liquidity_usd": liquidity,
        "buys_24h": buys,
        "sells_24h": sells,
    }


def test_normal_turnover_passes():
    assert detect_turnover_activity_risk(row()) == ()


def test_extreme_turnover_blocks():
    findings = detect_turnover_activity_risk(
        row(volume=300000, liquidity=10000)
    )

    assert any(
        item.code == "EXTREME_TURNOVER"
        and item.severity == "BLOCK"
        for item in findings
    )


def test_extreme_transaction_activity_blocks():
    findings = detect_turnover_activity_risk(
        row(buys=15000, sells=6000)
    )

    assert any(
        item.code == "EXTREME_TRANSACTION_ACTIVITY"
        for item in findings
    )
