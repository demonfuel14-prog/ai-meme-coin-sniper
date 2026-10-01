import json

from python import multi_timeframe_momentum as mtf


def snapshot(
    minute,
    price,
    liquidity,
    volume,
    buys,
    sells,
):
    return {
        "observed_at": (
            f"2026-10-01T00:{minute:02d}:00+00:00"
        ),
        "symbol": "TEST",
        "price_usd": price,
        "liquidity_usd": liquidity,
        "volume_24h_usd": volume,
        "buys_24h": buys,
        "sells_24h": sells,
        "price_change_windows": {
            "m5": 5.0,
        },
        "transaction_windows": {
            "m5": {
                "buys": 70,
                "sells": 30,
            },
            "h24": {
                "buys": buys,
                "sells": sells,
            },
        },
    }


def history():
    return [
        snapshot(
            0,
            1.00,
            10000,
            100000,
            1000,
            900,
        ),
        snapshot(
            1,
            1.02,
            10100,
            101000,
            1015,
            905,
        ),
        snapshot(
            5,
            1.08,
            10500,
            106000,
            1070,
            925,
        ),
        snapshot(
            10,
            1.12,
            10900,
            111000,
            1130,
            945,
        ),
        snapshot(
            14,
            1.17,
            11200,
            117000,
            1180,
            960,
        ),
        snapshot(
            15,
            1.20,
            11500,
            120000,
            1210,
            970,
        ),
    ]


def test_contract_is_research_only():
    result = mtf.contract()

    assert result[
        "simulation_only"
    ] is True

    assert result[
        "research_only"
    ] is True

    assert result[
        "controls_entries"
    ] is False

    assert result[
        "production_champion_mutation_allowed"
    ] is False

    assert result[
        "automatic_production_promotion_allowed"
    ] is False

    assert result[
        "live_execution_allowed"
    ] is False

    assert result[
        "timeframes_minutes"
    ] == [
        1,
        5,
        15,
    ]


def test_all_three_timeframes_are_calculated():
    result = (
        mtf.analyze_observations(
            history(),
            address="abc",
            symbol="TEST",
        )
    )

    assert result[
        "available_timeframes"
    ] == 3

    assert result[
        "direction"
    ] == "BULLISH"

    assert result[
        "strength"
    ] > 0

    assert set(
        result["timeframes"]
    ) == {
        "1m",
        "5m",
        "15m",
    }

    for key in (
        "1m",
        "5m",
        "15m",
    ):
        frame = (
            result[
                "timeframes"
            ][key]
        )

        assert frame[
            "available"
        ] is True

        assert frame[
            "price_change_pct"
        ] is not None

        assert frame[
            "liquidity_change_pct"
        ] is not None

        assert frame[
            "buy_pressure_pct"
        ] is not None


def test_bearish_direction_is_detected():
    rows = history()

    rows[-1] = snapshot(
        15,
        0.70,
        8000,
        130000,
        1020,
        1200,
    )

    result = (
        mtf.analyze_observations(
            rows,
            address="bear",
        )
    )

    assert result[
        "direction"
    ] == "BEARISH"

    assert result[
        "strength"
    ] > 0


def test_missing_history_reports_collecting():
    result = (
        mtf.analyze_observations(
            [
                snapshot(
                    15,
                    1.0,
                    10000,
                    100000,
                    1000,
                    900,
                )
            ],
            address="new",
        )
    )

    assert result[
        "timeframes"
    ]["1m"][
        "available"
    ] is False

    assert result[
        "timeframes"
    ]["15m"][
        "available"
    ] is False

    # Exact Dexscreener m5 evidence may
    # be used before repeated history fills.
    assert result[
        "timeframes"
    ]["5m"][
        "available"
    ] is True


def test_status_supports_phase22_list_shape(
    tmp_path,
):
    path = (
        tmp_path
        / "market.json"
    )

    path.write_text(
        json.dumps(
            {
                "tokens": {
                    "abc": history(),
                }
            }
        ),
        encoding="utf-8",
    )

    result = mtf.status(
        path
    )

    assert result[
        "tracked_tokens"
    ] == 1

    assert result[
        "tokens"
    ][0][
        "address"
    ] == "abc"

    assert result[
        "tokens"
    ][0][
        "direction"
    ] == "BULLISH"


def test_status_supports_nested_observation_shape(
    tmp_path,
):
    path = (
        tmp_path
        / "market.json"
    )

    path.write_text(
        json.dumps(
            {
                "tokens": {
                    "abc": {
                        "symbol": "TEST",
                        "observations": (
                            history()
                        ),
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    result = mtf.status(
        path
    )

    assert result[
        "tracked_tokens"
    ] == 1

    assert result[
        "tokens"
    ][0][
        "symbol"
    ] == "TEST"


def test_bad_data_fails_safe():
    result = (
        mtf.analyze_market_state(
            {
                "tokens": {
                    "bad": [
                        {
                            "observed_at": (
                                "2026-10-01T00:00:00+00:00"
                            ),
                            "price_usd": (
                                "not-a-number"
                            ),
                        }
                    ]
                }
            }
        )
    )

    assert result[
        "tracked_tokens"
    ] == 1

    assert result[
        "tokens"
    ][0][
        "direction"
    ] in {
        "UNKNOWN",
        "NEUTRAL",
    }
