from python.token_risk_contract import UNAVAILABLE_RISK_CHECKS
from python.token_risk_intelligence import (
    SAFETY,
    assess_observation,
    build_token_risk_intelligence,
    normalize_phase10_row,
)


def row(
    *,
    address="token-1",
    symbol="TOK",
    price=1.0,
    liquidity=50_000.0,
    volume=100_000.0,
    buys=100,
    sells=80,
):
    return {
        "timestamp": "2026-10-01T00:00:00+00:00",
        "address": address,
        "name": symbol,
        "symbol": symbol,
        "price": price,
        "liquidity_usd": liquidity,
        "volume_24h_usd": volume,
        "buys_24h": buys,
        "sells_24h": sells,
    }


def state(*rows):
    return {
        "tokens": {
            item["address"]: {
                "observations": [item]
            }
            for item in rows
        }
    }


def test_healthy_token_passes_existing_phase10_gate():
    result = assess_observation(row())

    assert result["classification"] == "PASS"
    assert result["phase10_entry_allowed"] is True
    assert result["simulated_entry_research_allowed"] is True
    assert result["research_entry_gate"] == "RISK_CLEARED"


def test_low_liquidity_warning_is_exposed():
    result = assess_observation(
        row(liquidity=10_000.0)
    )

    assert result["classification"] == "WARN"
    assert result["risk_score"] >= 30
    assert "LOW_LIQUIDITY" in result["finding_codes"]
    assert result["phase10_entry_allowed"] is True


def test_critical_liquidity_blocks_research_entry():
    result = assess_observation(
        row(liquidity=4_000.0)
    )

    assert result["classification"] == "BLOCK"
    assert result["phase10_entry_allowed"] is False
    assert result["simulated_entry_research_allowed"] is False
    assert "CRITICAL_LOW_LIQUIDITY" in result["finding_codes"]


def test_extreme_sell_pressure_blocks():
    result = assess_observation(
        row(
            buys=100,
            sells=400,
        )
    )

    assert result["classification"] == "BLOCK"
    assert "EXTREME_SELL_PRESSURE" in result["finding_codes"]


def test_extreme_turnover_blocks():
    result = assess_observation(
        row(
            liquidity=20_000.0,
            volume=600_000.0,
            buys=100,
            sells=80,
        )
    )

    assert result["classification"] == "BLOCK"
    assert "EXTREME_TURNOVER" in result["finding_codes"]


def test_missing_market_evidence_fails_closed():
    raw = row()
    raw["price"] = None

    normalized = normalize_phase10_row(
        raw["address"],
        raw,
    )

    result = assess_observation(normalized)

    assert result["classification"] == "BLOCK"
    assert "INVALID_PRICE" in result["finding_codes"]


def test_unavailable_onchain_checks_are_not_fabricated():
    result = assess_observation(row())

    assert set(result["unavailable_checks"]) == set(
        UNAVAILABLE_RISK_CHECKS
    )

    expected = {
        "holder_concentration",
        "mint_authority",
        "freeze_authority",
        "honeypot_status",
        "contract_audit",
        "developer_wallet_activity",
    }

    assert set(result["unavailable_checks"]) == expected


def test_summary_counts_pass_warn_block():
    payload = build_token_risk_intelligence(
        observation_state=state(
            row(
                address="pass",
                symbol="PASS",
            ),
            row(
                address="warn",
                symbol="WARN",
                liquidity=10_000.0,
            ),
            row(
                address="block",
                symbol="BLOCK",
                liquidity=4_000.0,
            ),
        )
    )

    assert payload["status"] == "ready"
    assert payload["tracked_tokens"] == 3
    assert payload["classification_counts"] == {
        "PASS": 1,
        "WARN": 1,
        "BLOCK": 1,
    }
    assert payload["risk_blocked_count"] == 1
    assert payload["risk_cleared_count"] == 2


def test_no_observations_is_collecting_not_fabricated():
    payload = build_token_risk_intelligence(
        observation_state={
            "tokens": {}
        }
    )

    assert payload["status"] == "collecting"
    assert payload["tracked_tokens"] == 0
    assert payload["tokens"] == []


def test_safety_boundary_is_research_only():
    assert SAFETY["research_only"] is True
    assert SAFETY["simulation_only"] is True
    assert SAFETY["controls_entries"] is False
    assert (
        SAFETY[
            "production_champion_mutation_allowed"
        ]
        is False
    )
    assert (
        SAFETY[
            "automatic_production_promotion_allowed"
        ]
        is False
    )
    assert SAFETY["live_execution_allowed"] is False
    assert (
        SAFETY[
            "fabricates_unavailable_onchain_evidence"
        ]
        is False
    )
