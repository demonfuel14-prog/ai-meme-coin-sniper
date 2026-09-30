from python.token_flow_risk import detect_flow_risk


def test_sell_only_flow_blocks():
    assert detect_flow_risk({
        "buys_24h": 0,
        "sells_24h": 20,
    })[0].severity == "BLOCK"


def test_extreme_sell_pressure_blocks():
    assert detect_flow_risk({
        "buys_24h": 100,
        "sells_24h": 400,
    })[0].severity == "BLOCK"


def test_balanced_flow_passes():
    assert detect_flow_risk({
        "buys_24h": 200,
        "sells_24h": 50,
    }) == ()
