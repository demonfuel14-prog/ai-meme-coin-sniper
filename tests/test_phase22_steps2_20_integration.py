from pathlib import Path

from python.phase22_winrate_intelligence import contract


def test_phase22_scanner_ordering_and_features():
    scanner = Path("python/meme_coin_scanner.py").read_text(
        encoding="utf-8-sig"
    )

    assert "record_phase22_market_snapshots(" in scanner
    assert "attach_phase22_features(" in scanner
    assert "record_phase22_counterfactual_scan(" in scanner
    assert "observe_phase22_pending_counterfactuals(" in scanner
    assert "maybe_run_phase22_research_cycle(" in scanner

    assert '"volume_windows": pair.get("volume") or {}' in scanner
    assert '"transaction_windows": pair.get("txns") or {}' in scanner
    assert '"pair_created_at": pair.get("pairCreatedAt")' in scanner

    module = Path(
        "python/phase22_winrate_intelligence.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    assert "tokens/v1/solana/" in module
    assert "BATCH_SIZE = 30" in module

    market_index = scanner.index(
        "# ---------------- PHASE 22 MARKET INTELLIGENCE ----------------"
    )

    counterfactual_index = scanner.index(
        "# ---------------- PHASE 22 COUNTERFACTUAL RESEARCH ----------------"
    )

    paper_index = scanner.index(
        "# ---------------- PAPER TRADING ----------------"
    )

    assert market_index < counterfactual_index < paper_index

    assert scanner.index(
        "observe_phase22_pending_counterfactuals()"
    ) < counterfactual_index

    assert scanner.index(
        "maybe_run_phase22_research_cycle()"
    ) > counterfactual_index


def test_phase22_paper_trading_stores_entry_telemetry():
    paper = Path(
        "python/paper_trading.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    for field in (
        '"volume_at_entry"',
        '"volume_24h_at_entry"',
        '"buys_at_entry"',
        '"sells_at_entry"',
        '"transactions_at_entry"',
        '"buy_sell_ratio_at_entry"',
        '"momentum_at_entry"',
        '"token_age_at_entry"',
        '"phase22_features_at_entry"',
    ):
        assert field in paper


def test_phase22_read_only_status_route():
    run_bot = Path(
        "run_bot.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    assert '@app.get("/phase22/win-rate")' in run_bot
    assert "return phase22_status(), 200" in run_bot

    assert '@app.get("/phase21/research")' in run_bot
    assert '@app.get("/phase20/safety")' in run_bot


def test_phase22_contract_keeps_execution_gates_closed():
    c = contract()

    assert c["simulation_only"] is True
    assert c["research_only"] is True

    assert (
        c["production_champion_mutation_allowed"]
        is False
    )

    assert (
        c["automatic_production_promotion_allowed"]
        is False
    )

    assert c["live_execution_allowed"] is False

    assert (
        c["probability_model_controls_entries"]
        is False
    )

    assert c["shadow_recommendations_only"] is True


def test_phase22_module_has_no_live_or_promotion_authority():
    module = Path(
        "python/phase22_winrate_intelligence.py"
    ).read_text(
        encoding="utf-8-sig"
    ).lower()

    forbidden = (
        "promote_challenger",
        "replace_champion_config_atomically",
        "send_transaction",
        "sign_transaction",
        "private_key",
        "seed_phrase",
    )

    for term in forbidden:
        assert term not in module