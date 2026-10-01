from python import (
    market_regime_classifier as phase9_classifier,
)

from python.market_regime_intelligence import (
    classify_current_feature_rows,
    classify_phase9_rows,
    confirmation_mix_by_regime,
    contract,
    performance_by_regime,
    phase9_bridge_status,
    status,
)


def feature(
    momentum,
    velocity,
):
    return {
        "price_change_m5_pct": (
            momentum
        ),
        "volume_velocity_ratio_m5_vs_h1": (
            velocity
        ),
        "buy_pressure_m5": 0.62,
        "volume_to_liquidity": 4.0,
    }


def trade(
    pnl,
    momentum,
    velocity,
):
    return {
        "status": "closed",
        "strategy_version": (
            "strategy_16"
        ),
        "score": 65,
        "realized_pnl_usd": pnl,
        "phase22_features_at_entry": (
            feature(
                momentum,
                velocity,
            )
        ),
    }


def test_contract_is_research_only():
    value = contract()

    assert value[
        "research_only"
    ] is True

    assert value[
        "controls_entries"
    ] is False

    assert value[
        "regime_controls_entries"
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


def test_phase9_bridge_is_available():
    value = (
        phase9_bridge_status()
    )

    assert value[
        "available"
    ] is True

    assert value[
        "classifier"
    ] == (
        "MarketRegimeClassifier"
    )


def test_phase9_adapter_delegates_to_existing_classifier(
    monkeypatch,
):
    classifier_type = getattr(
        phase9_classifier,
        "MarketRegimeClassifier",
    )

    sentinel = (
        "PHASE9_SENTINEL",
    )

    monkeypatch.setattr(
        classifier_type,
        "classify",
        lambda self, rows: sentinel,
    )

    assert (
        classify_phase9_rows(
            [
                {
                    "example": True
                }
            ]
        )
        == sentinel
    )


def test_current_regime_hot_momentum():
    result = (
        classify_current_feature_rows(
            [
                {
                    "address": "a",
                    "symbol": "A",
                    "features": (
                        feature(
                            8.0,
                            2.0,
                        )
                    ),
                },
                {
                    "address": "b",
                    "symbol": "B",
                    "features": (
                        feature(
                            7.0,
                            1.8,
                        )
                    ),
                },
            ]
        )
    )

    assert (
        result[
            "current_regime"
        ]
        == "hot_momentum"
    )

    assert (
        result[
            "classified_tokens"
        ]
        == 2
    )


def test_current_regime_negative_momentum():
    result = (
        classify_current_feature_rows(
            [
                {
                    "address": "a",
                    "features": (
                        feature(
                            -8.0,
                            1.0,
                        )
                    ),
                }
            ]
        )
    )

    assert (
        result[
            "current_regime"
        ]
        == "negative_momentum"
    )


def test_current_regime_cooling():
    result = (
        classify_current_feature_rows(
            [
                {
                    "address": "a",
                    "features": (
                        feature(
                            1.0,
                            0.4,
                        )
                    ),
                }
            ]
        )
    )

    assert (
        result[
            "current_regime"
        ]
        == "cooling"
    )


def test_empty_current_evidence_collects():
    result = (
        classify_current_feature_rows(
            []
        )
    )

    assert (
        result[
            "current_regime"
        ]
        == "collecting"
    )

    assert (
        result[
            "classified_tokens"
        ]
        == 0
    )


def test_performance_by_regime_uses_realized_pnl():
    result = (
        performance_by_regime(
            [
                trade(
                    10.0,
                    8.0,
                    2.0,
                ),
                trade(
                    -5.0,
                    7.0,
                    1.8,
                ),
                trade(
                    4.0,
                    -8.0,
                    1.0,
                ),
            ]
        )
    )

    assert (
        result[
            "classified_trades"
        ]
        == 3
    )

    hot = next(
        item
        for item in result[
            "regimes"
        ]
        if item[
            "regime"
        ] == "hot_momentum"
    )

    assert (
        hot[
            "observations"
        ]
        == 2
    )

    assert (
        hot[
            "wins"
        ]
        == 1
    )

    assert (
        hot[
            "losses"
        ]
        == 1
    )

    assert (
        hot[
            "total_realized_pnl_usd"
        ]
        == 5.0
    )

    assert (
        hot[
            "profit_factor"
        ]
        == 2.0
    )


def test_missing_entry_features_are_not_fabricated():
    result = (
        performance_by_regime(
            [
                {
                    "status": "closed",
                    "realized_pnl_usd": (
                        10.0
                    ),
                }
            ]
        )
    )

    assert (
        result[
            "classified_trades"
        ]
        == 0
    )

    assert (
        result[
            "unclassified_trades"
        ]
        == 1
    )


def test_confirmation_mix_is_grouped_by_regime():
    current = {
        "tokens": [
            {
                "address": "a",
                "regime": (
                    "hot_momentum"
                ),
            },
            {
                "address": "b",
                "regime": (
                    "cooling"
                ),
            },
        ]
    }

    confirmation = {
        "tokens": [
            {
                "address": "a",
                "decision": "ENTER",
            },
            {
                "address": "b",
                "decision": "WAIT",
            },
        ]
    }

    result = (
        confirmation_mix_by_regime(
            current=current,
            confirmation_payload=(
                confirmation
            ),
        )
    )

    hot = next(
        item
        for item in result
        if item[
            "regime"
        ] == "hot_momentum"
    )

    cooling = next(
        item
        for item in result
        if item[
            "regime"
        ] == "cooling"
    )

    assert hot[
        "ENTER"
    ] == 1

    assert cooling[
        "WAIT"
    ] == 1


def test_status_remains_non_authoritative():
    current = {
        "current_regime": (
            "hot_momentum"
        ),
        "classified_tokens": 1,
        "tracked_market_addresses": 1,
        "regime_counts": {
            "hot_momentum": 1
        },
        "tokens": [
            {
                "address": "a",
                "regime": (
                    "hot_momentum"
                ),
            }
        ],
    }

    result = status(
        closed_trades=[
            trade(
                5.0,
                8.0,
                2.0,
            )
        ],
        current_override=current,
        confirmation_payload={
            "tokens": [
                {
                    "address": "a",
                    "decision": "ENTER",
                }
            ]
        },
    )

    assert result[
        "research_only"
    ] is True

    assert result[
        "regime_controls_entries"
    ] is False

    assert result[
        "current"
    ][
        "current_regime"
    ] == "hot_momentum"

    assert result[
        "paper_performance_by_regime"
    ][
        "classified_trades"
    ] == 1
