from python.data_integrity_risk import detect_data_integrity_risk


def row():
    return {
        "price": 1,
        "liquidity_usd": 50000,
        "volume_24h_usd": 60000,
        "buys_24h": 100,
        "sells_24h": 50,
        "address": "token",
        "symbol": "TOK",
    }


def test_valid_market_data_has_no_integrity_findings():
    assert detect_data_integrity_risk(row()) == ()


def test_invalid_price_blocks():
    value = row()
    value["price"] = 0

    findings = detect_data_integrity_risk(value)

    assert findings[0].code == "INVALID_PRICE"
    assert findings[0].severity == "BLOCK"


def test_negative_counts_block():
    value = row()
    value["sells_24h"] = -1

    assert any(
        finding.code == "INVALID_SELLS"
        for finding in detect_data_integrity_risk(value)
    )
