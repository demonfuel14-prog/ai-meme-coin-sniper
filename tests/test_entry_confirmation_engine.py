from python.entry_confirmation_engine import (
    _score_from_snapshot,
    contract,
    evaluate_confirmation,
    status,
)


def bullish_momentum():
    return {
        "address": "abc",
        "symbol": "TST",
        "direction": "BULLISH",
        "strength": 82.0,
        "timeframes": {
            "1m": {
                "available": True,
                "direction": "BULLISH",
                "strength": 80.0,
                "price_change_pct": 1.2,
                "buy_pressure_pct": 66.0,
            },
            "5m": {
                "available": True,
                "direction": "BULLISH",
                "strength": 78.0,
                "price_change_pct": 2.0,
                "buy_pressure_pct": 63.0,
            },
            "15m": {
                "available": True,
                "direction": "BULLISH",
                "strength": 70.0,
                "price_change_pct": 1.0,
                "buy_pressure_pct": 58.0,
            },
        },
    }


def good_liquidity():
    return {
        "address": "abc",
        "symbol": "TST",
        "grade": "B",
        "quality_score": 78.0,
        "sudden_deterioration": False,
    }


def test_contract_is_research_only():
    value = contract()

    assert value[
        "research_only"
    ] is True

    assert value[
        "shadow_decision_only"
    ] is True

    assert value[
        "controls_entries"
    ] is False

    assert value[
        "production_champion_mutation_allowed"
    ] is False

    assert value[
        "automatic_production_promotion_allowed"
    ] is False

    assert value[
        "live_execution_allowed"
    ] is False


def test_base_score_alone_does_not_enter():
    result = evaluate_confirmation(
        address="abc",
        symbol="TST",
        base_score=80,
        momentum={
            "direction": "NEUTRAL",
            "strength": 10,
            "timeframes": {},
        },
        liquidity=good_liquidity(),
    )

    assert (
        result["decision"]
        == "WAIT"
    )

    assert (
        result[
            "base_score_passed"
        ]
        is True
    )

    assert (
        result[
            "confirmation_count"
        ]
        == 0
    )


def test_confirmed_setup_enters_shadow_gate():
    result = evaluate_confirmation(
        address="abc",
        symbol="TST",
        base_score=60,
        momentum=bullish_momentum(),
        liquidity=good_liquidity(),
    )

    assert (
        result["decision"]
        == "ENTER"
    )

    assert (
        result[
            "confirmation_count"
        ]
        >= 3
    )

    assert result[
        "confirmations"
    ][
        "breakout"
    ] is True

    assert result[
        "confirmations"
    ][
        "continued_buying_pressure"
    ] is True


def test_low_base_score_rejects():
    result = evaluate_confirmation(
        address="abc",
        symbol="TST",
        base_score=50,
        momentum=bullish_momentum(),
        liquidity=good_liquidity(),
    )

    assert (
        result["decision"]
        == "REJECT"
    )

    assert (
        "BASE_SCORE_BELOW_THRESHOLD"
        in result["reasons"]
    )


def test_liquidity_deterioration_rejects():
    liquidity = good_liquidity()

    liquidity[
        "sudden_deterioration"
    ] = True

    result = evaluate_confirmation(
        address="abc",
        symbol="TST",
        base_score=80,
        momentum=bullish_momentum(),
        liquidity=liquidity,
    )

    assert (
        result["decision"]
        == "REJECT"
    )

    assert (
        "LIQUIDITY_DETERIORATION"
        in result["reasons"]
    )


def test_weak_liquidity_grade_rejects():
    liquidity = good_liquidity()

    liquidity["grade"] = "F"

    result = evaluate_confirmation(
        address="abc",
        symbol="TST",
        base_score=80,
        momentum=bullish_momentum(),
        liquidity=liquidity,
    )

    assert (
        result["decision"]
        == "REJECT"
    )

    assert (
        "WEAK_LIQUIDITY_QUALITY"
        in result["reasons"]
    )


def test_strong_bearish_momentum_rejects():
    momentum = bullish_momentum()

    momentum[
        "direction"
    ] = "BEARISH"

    momentum[
        "strength"
    ] = 90

    result = evaluate_confirmation(
        address="abc",
        symbol="TST",
        base_score=80,
        momentum=momentum,
        liquidity=good_liquidity(),
    )

    assert (
        result["decision"]
        == "REJECT"
    )

    assert (
        "STRONG_BEARISH_MOMENTUM"
        in result["reasons"]
    )


def test_score_can_be_derived_from_market_snapshot():
    score = _score_from_snapshot(
        {
            "liquidity_usd": 20_000,
            "volume_24h_usd": 60_000,
            "buys_24h": 200,
            "sells_24h": 100,
        }
    )

    assert score == 80


def test_status_joins_momentum_liquidity_and_score():
    result = status(
        momentum_payload={
            "tokens": [
                bullish_momentum()
            ]
        },
        liquidity_payload={
            "tokens": [
                good_liquidity()
            ]
        },
        market_payload={
            "tokens": {
                "abc": {
                    "observations": [
                        {
                            "timestamp": (
                                "2026-01-01T00:00:00+00:00"
                            ),
                            "address": "abc",
                            "symbol": "TST",
                            "score": 80,
                            "liquidity_usd": 20_000,
                            "volume_24h_usd": 60_000,
                            "buys_24h": 200,
                            "sells_24h": 100,
                        }
                    ]
                }
            }
        },
    )

    assert (
        result[
            "tracked_tokens"
        ]
        == 1
    )

    assert (
        result[
            "decision_summary"
        ][
            "ENTER"
        ]
        == 1
    )

    token = result[
        "tokens"
    ][0]

    assert (
        token["base_score"]
        == 80
    )

    assert (
        token["decision"]
        == "ENTER"
    )
