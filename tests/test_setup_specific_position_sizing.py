from python.setup_specific_position_sizing import (
    MAX_RESEARCH_SIZE_USD,
    SAFETY,
    build_research_sizing,
    propose_research_size,
    status,
)


def confirmation(
    decision="ENTER",
    count=4,
):
    return {
        "address": "abc",
        "symbol": "ABC",
        "decision": decision,
        "confirmation_count": count,
        "confirmations": {
            "breakout": True,
            "pullback_hold": True,
            "continued_buying_pressure": True,
            "consecutive_confirmation": True,
        },
        "base_score": 80,
    }


def liquidity(
    grade="A",
    quality=95.0,
    *,
    usd=100_000.0,
    deteriorating=False,
):
    return {
        "address": "abc",
        "symbol": "ABC",
        "grade": grade,
        "quality_score": quality,
        "liquidity_usd": usd,
        "sudden_deterioration": (
            deteriorating
        ),
    }


def risk(
    classification="PASS",
    score=5.0,
):
    return {
        "address": "abc",
        "symbol": "ABC",
        "classification": (
            classification
        ),
        "risk_score": score,
        "phase10_entry_allowed": (
            classification
            != "BLOCK"
        ),
    }


def regime(
    name="hot_momentum",
    *,
    observations=25,
    expectancy=2.0,
    profit_factor=1.4,
):
    return {
        "regime": name,
        "performance": {
            "observations": (
                observations
            ),
            "average_realized_pnl_usd": (
                expectancy
            ),
            "profit_factor": (
                profit_factor
            ),
        },
    }


def proposal(
    **overrides,
):
    args = {
        "address": "abc",
        "symbol": "ABC",
        "confirmation": (
            confirmation()
        ),
        "liquidity": (
            liquidity()
        ),
        "risk": (
            risk()
        ),
        "regime": (
            regime()
        ),
    }

    args.update(
        overrides
    )

    return propose_research_size(
        **args
    )


def test_safety_contract_is_research_only():
    assert SAFETY[
        "research_only"
    ] is True

    assert SAFETY[
        "simulation_only"
    ] is True

    assert SAFETY[
        "controls_production_position_size"
    ] is False

    assert SAFETY[
        "controls_production_entries"
    ] is False

    assert SAFETY[
        "mutates_paper_history"
    ] is False

    assert SAFETY[
        "production_champion_mutation_allowed"
    ] is False

    assert SAFETY[
        "automatic_production_promotion_allowed"
    ] is False

    assert SAFETY[
        "live_execution_allowed"
    ] is False


def test_reject_and_wait_get_zero_size():
    for decision in (
        "REJECT",
        "WAIT",
    ):
        result = proposal(
            confirmation=(
                confirmation(
                    decision=decision
                )
            )
        )

        assert result[
            "proposed_size_usd"
        ] == 0.0

        assert result[
            "status"
        ] == "NO_SIZE"


def test_token_risk_block_gets_zero_size():
    result = proposal(
        risk=risk(
            classification="BLOCK",
            score=80,
        )
    )

    assert result[
        "proposed_size_usd"
    ] == 0.0

    assert result[
        "status"
    ] == "BLOCKED"


def test_liquidity_deterioration_gets_zero_size():
    result = proposal(
        liquidity=liquidity(
            deteriorating=True
        )
    )

    assert result[
        "proposed_size_usd"
    ] == 0.0

    assert result[
        "status"
    ] == "BLOCKED"


def test_confirmation_count_derives_quality():
    result = proposal(
        confirmation=confirmation(
            count=3
        )
    )

    assert result[
        "confirmation_score"
    ] == 75.0

    assert result[
        "setup_quality_score"
    ] is not None


def test_strong_setup_is_capped_at_research_maximum():
    result = proposal()

    assert result[
        "proposed_size_usd"
    ] > 0

    assert result[
        "proposed_size_usd"
    ] <= MAX_RESEARCH_SIZE_USD

    assert result[
        "status"
    ] == "PROPOSED"


def test_warn_risk_sizes_smaller_than_pass():
    passed = proposal()

    warned = proposal(
        risk=risk(
            classification="WARN",
            score=40,
        )
    )

    assert warned[
        "proposed_size_usd"
    ] < passed[
        "proposed_size_usd"
    ]


def test_lower_liquidity_grade_sizes_smaller():
    high = proposal()

    lower = proposal(
        liquidity=liquidity(
            grade="D",
            quality=45.0,
        )
    )

    assert lower[
        "proposed_size_usd"
    ] < high[
        "proposed_size_usd"
    ]


def test_execution_liquidity_cap_is_enforced():
    result = proposal(
        liquidity=liquidity(
            grade="A",
            quality=95.0,
            usd=5_000.0,
        )
    )

    assert result[
        "liquidity_cap_usd"
    ] == 100.0

    assert result[
        "proposed_size_usd"
    ] <= 100.0


def test_validated_regime_evidence_adjusts_research_size():
    positive = proposal(
        regime=regime(
            observations=25,
            expectancy=2.0,
            profit_factor=1.4,
        )
    )

    negative = proposal(
        regime=regime(
            observations=25,
            expectancy=-2.0,
            profit_factor=0.7,
        )
    )

    assert positive[
        "multipliers"
    ][
        "regime"
    ] == 1.10

    assert negative[
        "multipliers"
    ][
        "regime"
    ] == 0.75

    assert negative[
        "proposed_size_usd"
    ] < positive[
        "proposed_size_usd"
    ]


def test_exact_addon_status_shapes_bridge_together():
    confirmation_payload = {
        "tokens": [
            confirmation()
        ]
    }

    liquidity_payload = {
        "tokens": [
            liquidity()
        ]
    }

    risk_payload = {
        "tokens": [
            risk()
        ]
    }

    regime_payload = {
        "current": {
            "current_regime": (
                "hot_momentum"
            ),
            "tokens": [
                {
                    "address": "abc",
                    "symbol": "ABC",
                    "regime": (
                        "hot_momentum"
                    ),
                }
            ],
        },
        "paper_performance_by_regime": {
            "hot_momentum": {
                "observations": 25,
                "average_realized_pnl_usd": (
                    2.0
                ),
                "profit_factor": 1.4,
            }
        },
    }

    rows = build_research_sizing(
        confirmation_payload=(
            confirmation_payload
        ),
        liquidity_payload=(
            liquidity_payload
        ),
        risk_payload=(
            risk_payload
        ),
        regime_payload=(
            regime_payload
        ),
    )

    assert len(
        rows
    ) == 1

    assert rows[
        0
    ][
        "address"
    ] == "abc"

    assert rows[
        0
    ][
        "regime"
    ] == "hot_momentum"

    assert rows[
        0
    ][
        "proposed_size_usd"
    ] > 0


def test_status_collects_when_no_current_setups_exist():
    result = status(
        confirmation_payload={
            "tokens": []
        },
        liquidity_payload={
            "tokens": []
        },
        risk_payload={
            "tokens": []
        },
        regime_payload={
            "current": {
                "current_regime": (
                    "collecting"
                ),
                "tokens": [],
            },
            "paper_performance_by_regime": {},
        },
    )

    assert result[
        "status"
    ] == "collecting"

    assert result[
        "tracked_setups"
    ] == 0

    assert result[
        "proposed_setups"
    ] == 0

    assert result[
        "average_proposed_size_usd"
    ] is None

    assert result[
        "controls_production_position_size"
    ] is False
