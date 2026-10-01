import json

from datetime import (
    datetime,
    timedelta,
    timezone,
)

from python.liquidity_quality_intelligence import (
    analyze_observations,
    contract,
    status,
)


def observations(
    liquidities,
    *,
    volume=80_000,
):
    base = datetime(
        2026,
        1,
        1,
        tzinfo=timezone.utc,
    )

    result = []

    for index, liquidity in enumerate(
        liquidities
    ):
        result.append(
            {
                "timestamp": (
                    base
                    + timedelta(
                        minutes=index * 5
                    )
                ).isoformat(),
                "address": "abc",
                "symbol": "TST",
                "liquidity_usd": liquidity,
                "volume_24h_usd": volume,
            }
        )

    return result


def test_contract_is_research_only():
    value = contract()

    assert value[
        "research_only"
    ] is True

    assert value[
        "simulation_only"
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


def test_stable_liquidity_scores_well():
    result = analyze_observations(
        observations(
            [
                100_000,
                101_000,
                100_500,
            ]
        ),
        address="abc",
    )

    assert result[
        "grade"
    ] in {
        "A",
        "B",
    }

    assert (
        result[
            "liquidity_stability_score"
        ]
        > 90
    )

    assert result[
        "sudden_deterioration"
    ] is False


def test_deterioration_is_detected():
    result = analyze_observations(
        observations(
            [
                100_000,
                90_000,
                60_000,
            ]
        ),
        address="abc",
    )

    assert result[
        "sudden_deterioration"
    ] is True

    assert result[
        "grade"
    ] in {
        "D",
        "F",
    }

    assert (
        result[
            "liquidity_trend_pct"
        ]
        <= -35
    )


def test_volume_to_liquidity_turnover():
    result = analyze_observations(
        observations(
            [
                100_000,
                100_000,
            ],
            volume=50_000,
        ),
        address="abc",
    )

    assert abs(
        result[
            "volume_to_liquidity"
        ]
        - 0.5
    ) < 1e-9


def test_single_observation_collects():
    result = analyze_observations(
        observations(
            [
                100_000,
            ]
        ),
        address="abc",
    )

    assert (
        result["grade"]
        == "COLLECTING"
    )

    assert (
        result[
            "quality_score"
        ]
        is None
    )


def test_status_supports_observation_bucket(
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
                        "observations": (
                            observations(
                                [
                                    100_000,
                                    100_500,
                                ]
                            )
                        )
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    result = status(
        market_path=path
    )

    assert (
        result[
            "tracked_tokens"
        ]
        == 1
    )

    assert (
        result["tokens"][0][
            "address"
        ]
        == "abc"
    )


def test_status_supports_flat_token_list(
    tmp_path,
):
    rows = observations(
        [
            100_000,
            100_500,
        ]
    )

    path = (
        tmp_path
        / "market.json"
    )

    path.write_text(
        json.dumps(
            {
                "tokens": rows
            }
        ),
        encoding="utf-8",
    )

    result = status(
        market_path=path
    )

    assert (
        result[
            "tracked_tokens"
        ]
        == 1
    )

    assert (
        result[
            "grade_summary"
        ][
            "COLLECTING"
        ]
        == 0
    )
