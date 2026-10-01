import json
from pathlib import Path

import pytest

import python.trade_quality_learning as tql


def _providers(address="TOKEN"):
    return {
        "multi_timeframe_momentum": {
            "tokens": [
                {
                    "address": address,
                    "direction":
                        "BULLISH",
                    "strength": 82,
                }
            ]
        },
        "liquidity_quality": {
            "rows": [
                {
                    "address": address,
                    "grade": "A",
                }
            ]
        },
        "entry_confirmation": {
            "rows": [
                {
                    "address": address,
                    "decision": "ENTER",
                }
            ]
        },
        "market_regime": {
            "rows": [
                {
                    "address": address,
                    "regime":
                        "hot_momentum",
                }
            ]
        },
        "token_risk": {
            "rows": [
                {
                    "address": address,
                    "classification":
                        "PASS",
                }
            ]
        },
        "setup_specific_position_sizing": {
            "rows": [
                {
                    "address": address,
                    "setup_quality":
                        "HIGH",
                    "proposed_research_size_usd":
                        125.0,
                }
            ]
        },
    }


def _position(
    execution_id="entry-1",
    address="TOKEN",
):
    return {
        "entry_execution_id":
            execution_id,
        "address":
            address,
        "symbol":
            "TOK",
        "strategy_version":
            "strategy_16",
        "opened_at":
            "2026-10-01T00:00:00+00:00",
        "score_at_entry":
            75,
        "entry_price":
            1.0,
        "entry_filled_usd":
            100.0,
        "entry_fees_usd":
            0.31,
        "initial_cost_basis_usd":
            100.31,
    }


def _token(address="TOKEN"):
    return {
        "address":
            address,
        "symbol":
            "TOK",
        "score":
            75,
        "price":
            1.0,
        "liquidity":
            50000,
        "volume_24h":
            100000,
        "buys":
            100,
        "sells":
            50,
        "transactions":
            150,
    }


def test_research_only_contract():
    assert tql.RESEARCH_ONLY is True
    assert tql.SIMULATION_ONLY is True

    assert (
        tql.CONTROLS_PRODUCTION_ENTRIES
        is False
    )

    assert (
        tql.CONTROLS_PRODUCTION_POSITION_SIZE
        is False
    )

    assert (
        tql.CONTROLS_PRODUCTION_EXITS
        is False
    )

    assert (
        tql.MUTATES_EXISTING_PAPER_HISTORY
        is False
    )

    assert (
        tql.PRODUCTION_CHAMPION_MUTATION_ALLOWED
        is False
    )

    assert (
        tql.AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED
        is False
    )

    assert (
        tql.LIVE_EXECUTION_ALLOWED
        is False
    )


def test_complete_entry_feature_snapshot():
    state = (
        tql.build_entry_feature_state(
            _token(),
            _providers(),
        )
    )

    intelligence = state[
        "intelligence"
    ]

    assert (
        intelligence[
            "multi_timeframe_momentum"
        ]["direction"]
        == "BULLISH"
    )

    assert (
        intelligence[
            "liquidity_quality"
        ]["grade"]
        == "A"
    )

    assert (
        intelligence[
            "entry_confirmation"
        ]["decision"]
        == "ENTER"
    )

    assert (
        intelligence[
            "market_regime"
        ]["regime"]
        == "hot_momentum"
    )

    assert (
        intelligence[
            "token_risk"
        ]["classification"]
        == "PASS"
    )

    assert (
        intelligence[
            "setup_specific_position_sizing"
        ]["setup_quality"]
        == "HIGH"
    )


def test_missing_feature_evidence_not_fabricated():
    state = (
        tql.build_entry_feature_state(
            _token("OTHER"),
            _providers("TOKEN"),
        )
    )

    assert all(
        value is None
        for value in
        state["intelligence"].values()
    )


def test_entry_evidence_is_idempotent(
    tmp_path,
):
    path = (
        tmp_path
        / "evidence.json"
    )

    first = (
        tql.record_entry_evidence(
            _position(),
            _token(),
            path,
            _providers(),
        )
    )

    second = (
        tql.record_entry_evidence(
            _position(),
            _token(),
            path,
            _providers(),
        )
    )

    assert first["recorded"] is True
    assert second["recorded"] is False

    assert len(
        tql.load_evidence(
            path
        )["entries"]
    ) == 1


def test_noncanonical_history_fails_closed(
    monkeypatch,
    tmp_path,
):
    canonical = (
        tmp_path
        / "canonical.json"
    )

    other = (
        tmp_path
        / "other.json"
    )

    monkeypatch.setattr(
        tql,
        "PAPER_HISTORY_PATH",
        canonical,
    )

    assert (
        tql.should_capture_history(
            canonical
        )
        is True
    )

    assert (
        tql.should_capture_history(
            other
        )
        is False
    )


def test_pytest_runtime_sidecar_guard(
    monkeypatch,
    tmp_path,
):
    canonical = (
        tmp_path
        / "paper.json"
    )

    monkeypatch.setattr(
        tql,
        "PAPER_HISTORY_PATH",
        canonical,
    )

    monkeypatch.setenv(
        "PYTEST_CURRENT_TEST",
        "active",
    )

    result = (
        tql.record_entry_evidence_for_history(
            canonical,
            _position(),
            _token(),
        )
    )

    assert (
        result["recorded"]
        is False
    )

    assert (
        result["reason"]
        == "pytest_guard"
    )


def test_outcome_uses_normalized_original_basis():
    entry = {
        "entry_key":
            "execution:entry-1",
        "feature_state": {},
    }

    trade = {
        **_position(),
        "status":
            "closed",
        "closed_at":
            "2026-10-01T00:10:00+00:00",
        "realized_pnl_usd":
            -10.38,
        "realized_pnl_pct":
            -92661.0,
        "exit_reason":
            "simulated stop-loss",
    }

    linked, summary = (
        tql.link_closed_outcomes(
            [entry],
            [trade],
        )
    )

    outcome = linked[0][
        "outcome"
    ]

    assert summary["linked"] == 1

    assert (
        outcome[
            "after_fee_pnl_usd"
        ]
        == -10.38
    )

    expected = (
        -10.38
        / 100.31
        * 100.0
    )

    assert (
        outcome[
            "after_fee_return_pct"
        ]
        == pytest.approx(
            expected
        )
    )


def test_outcome_link_does_not_mutate_history():
    trade = {
        **_position(),
        "status":
            "closed",
        "realized_pnl_usd":
            10.0,
        "realized_pnl_pct":
            9.0,
        "exit_reason":
            "simulated take-profit",
    }

    before = json.dumps(
        trade,
        sort_keys=True,
    )

    tql.link_closed_outcomes(
        [
            {
                "entry_key":
                    "execution:entry-1",
                "feature_state": {},
            }
        ],
        [trade],
    )

    after = json.dumps(
        trade,
        sort_keys=True,
    )

    assert before == after


def test_winning_and_losing_patterns():
    rows = []

    for index, pnl in enumerate(
        (
            10.0,
            12.0,
            8.0,
            -7.0,
            -9.0,
            -8.0,
        )
    ):
        providers = _providers()

        providers[
            "entry_confirmation"
        ]["rows"][0][
            "decision"
        ] = (
            "ENTER"
            if index < 3
            else "WAIT"
        )

        rows.append(
            {
                "feature_state":
                    tql.build_entry_feature_state(
                        _token(),
                        providers,
                    ),
                "outcome": {
                    "after_fee_pnl_usd":
                        pnl,
                },
            }
        )

    result = tql.learn_patterns(
        rows,
        min_samples=3,
    )

    assert any(
        row["feature"]
        == "Entry Confirmation"
        and row["value"]
        == "ENTER"
        for row in
        result["winning_patterns"]
    )

    assert any(
        row["feature"]
        == "Entry Confirmation"
        and row["value"]
        == "WAIT"
        for row in
        result["losing_patterns"]
    )


def test_pairwise_feature_learning():
    rows = []

    for pnl in (
        10.0,
        11.0,
        12.0,
    ):
        rows.append(
            {
                "feature_state":
                    tql.build_entry_feature_state(
                        _token(),
                        _providers(),
                    ),
                "outcome": {
                    "after_fee_pnl_usd":
                        pnl,
                },
            }
        )

    result = tql.learn_patterns(
        rows,
        min_samples=3,
    )

    assert any(
        row["pattern_type"]
        == "pair"
        for row in
        result["winning_patterns"]
    )


def test_minimum_sample_protection():
    row = {
        "feature_state":
            tql.build_entry_feature_state(
                _token(),
                _providers(),
            ),
        "outcome": {
            "after_fee_pnl_usd":
                10.0,
        },
    }

    result = tql.learn_patterns(
        [row],
        min_samples=3,
    )

    assert (
        result["winning_patterns"]
        == []
    )


def test_old_trades_remain_explicitly_unlinked(
    tmp_path,
):
    evidence = (
        tmp_path
        / "evidence.json"
    )

    history = (
        tmp_path
        / "paper.json"
    )

    history.write_text(
        json.dumps(
            {
                "closed_trades": [
                    {
                        "status":
                            "closed"
                    },
                    {
                        "status":
                            "closed"
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    data = tql.status(
        evidence,
        history,
    )

    assert (
        data[
            "historical_unlinked_closed_trades"
        ]
        == 2
    )

    assert (
        data["linked_outcomes"]
        == 0
    )


def test_exact_token_risk_provider_api():
    source = Path(
        "python/trade_quality_learning.py"
    ).read_text(
        encoding="utf-8"
    )

    assert (
        "build_token_risk_intelligence"
        in source
    )

    assert (
        "status as risk_status"
        not in source
    )


def test_papertrader_hook_once():
    source = Path(
        "python/paper_trading.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    assert (
        source.count(
            "PHASE24_TRADE_QUALITY_LEARNING_BEGIN"
        )
        == 1
    )

    assert (
        source.count(
            "PHASE24_TRADE_QUALITY_LEARNING_END"
        )
        == 1
    )
