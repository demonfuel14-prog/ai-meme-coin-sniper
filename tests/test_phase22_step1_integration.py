from pathlib import Path


def test_phase22_scanner_integration_is_research_only():
    scanner = Path(
        "python/meme_coin_scanner.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    module = Path(
        "python/phase22_counterfactual.py"
    ).read_text(
        encoding="utf-8-sig"
    ).lower()

    assert (
        "record_phase22_counterfactual_scan("
        in scanner
    )

    assert (
        "# ---------------- phase 22 counterfactual research ----------------"
        in scanner.lower()
    )

    assert (
        "# ---------------- paper trading ----------------"
        in scanner.lower()
    )

    forbidden = (
        "promote_challenger",
        "send_transaction",
        "sign_transaction",
        "private_key",
        "seed_phrase",
        "replace_champion_config_atomically",
    )

    for item in forbidden:
        assert item not in module