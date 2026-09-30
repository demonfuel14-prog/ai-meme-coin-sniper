import json
from pathlib import Path

from python.phase22_counterfactual import (
    load_state,
    record_scan,
    rejection_reasons,
    status,
)


def token(
    address="TOKEN1",
    *,
    price=1.0,
    score=50,
    liquidity=20_000,
    volume=50_000,
    buys=200,
    sells=100,
):
    return {
        "address": address,
        "name": "Test Token",
        "symbol": "TEST",
        "price": price,
        "liquidity": liquidity,
        "volume_24h": volume,
        "buys": buys,
        "sells": sells,
        "transactions": buys + sells,
        "score": score,
    }


def test_rejected_token_is_recorded(tmp_path):
    path = tmp_path / "counterfactual.json"

    result = record_scan(
        [token()],
        score_threshold=65,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
        path=path,
        observed_at="2026-09-30T00:00:00+00:00",
    )

    assert result["added"] == 1
    assert result["pending"] == 1

    state = load_state(path)

    assert len(state["records"]) == 1

    record = state["records"][0]

    assert record["rejected"] is True
    assert record["score"] == 50
    assert record["score_threshold"] == 65
    assert record["outcome"] == "pending"

    assert (
        "score_below_threshold"
        in record["rejection_reasons"]
    )

    assert abs(
        record[
            "counterfactual_stop_loss_price"
        ]
        - 0.925
    ) < 1e-9

    assert abs(
        record[
            "counterfactual_take_profit_price"
        ]
        - 1.20
    ) < 1e-9


def test_passing_token_not_recorded(tmp_path):
    path = tmp_path / "counterfactual.json"

    result = record_scan(
        [token(score=65)],
        score_threshold=65,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
        path=path,
    )

    assert result["added"] == 0
    assert result["total"] == 0


def test_same_token_not_double_counted(tmp_path):
    path = tmp_path / "counterfactual.json"

    record_scan(
        [token()],
        score_threshold=65,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
        path=path,
        observed_at="2026-09-30T00:00:00+00:00",
    )

    result = record_scan(
        [token(price=1.05)],
        score_threshold=65,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
        path=path,
        observed_at="2026-09-30T00:01:00+00:00",
    )

    assert result["added"] == 0
    assert result["total"] == 1

    state = load_state(path)

    assert (
        state["records"][0][
            "future_observations"
        ]
        == 1
    )


def test_rejected_token_can_resolve_would_win(
    tmp_path,
):
    path = tmp_path / "counterfactual.json"

    record_scan(
        [token(price=1.0)],
        score_threshold=65,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
        path=path,
        observed_at="2026-09-30T00:00:00+00:00",
    )

    result = record_scan(
        [token(price=1.21)],
        score_threshold=65,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
        path=path,
        observed_at="2026-09-30T00:01:00+00:00",
    )

    assert result["would_win"] == 1
    assert result["would_lose"] == 0
    assert result["pending"] == 0

    state = load_state(path)

    assert (
        state["records"][0]["outcome"]
        == "would_win"
    )


def test_rejected_token_can_resolve_would_lose(
    tmp_path,
):
    path = tmp_path / "counterfactual.json"

    record_scan(
        [token(price=1.0)],
        score_threshold=65,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
        path=path,
        observed_at="2026-09-30T00:00:00+00:00",
    )

    result = record_scan(
        [token(price=0.92)],
        score_threshold=65,
        stop_loss_pct=7.5,
        take_profit_pct=20.0,
        path=path,
        observed_at="2026-09-30T00:01:00+00:00",
    )

    assert result["would_win"] == 0
    assert result["would_lose"] == 1
    assert result["pending"] == 0


def test_rejection_reason_capture():
    reasons = rejection_reasons(
        token(
            score=0,
            volume=150_000,
            buys=100,
            sells=100,
        ),
        65,
    )

    assert "excluded_volume_band" in reasons
    assert "insufficient_buy_pressure" in reasons
    assert "score_below_threshold" in reasons


def test_status_is_research_only(tmp_path):
    path = tmp_path / "counterfactual.json"

    s = status(path)

    assert s["simulation_only"] is True

    assert (
        s[
            "production_champion_mutation_allowed"
        ]
        is False
    )

    assert (
        s[
            "automatic_production_promotion_allowed"
        ]
        is False
    )

    assert s["live_execution_allowed"] is False