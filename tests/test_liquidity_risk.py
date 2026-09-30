from python.liquidity_risk import detect_liquidity_risk


def test_critical_liquidity_blocks():
    finding = detect_liquidity_risk({"liquidity_usd": 1000})[0]
    assert finding.severity == "BLOCK"


def test_warning_liquidity_warns():
    finding = detect_liquidity_risk({"liquidity_usd": 10000})[0]
    assert finding.severity == "WARN"


def test_healthy_liquidity_has_no_finding():
    assert detect_liquidity_risk({"liquidity_usd": 50000}) == ()
