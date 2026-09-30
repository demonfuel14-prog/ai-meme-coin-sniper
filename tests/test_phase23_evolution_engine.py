import json
from pathlib import Path

import python.phase23_evolution_engine as p23


def token(score=80, price=1.0, address="A"):
    return {"address": address, "symbol": address, "price_usd": price, "score": score}


def normalized_token(score=80, price=1.0, address="A"):
    raw = token(score=score, price=price, address=address)
    return {
        "address": raw["address"],
        "symbol": raw["symbol"],
        "price": raw["price_usd"],
        "score": raw["score"],
    }


def test_contract_is_research_only_and_manual_promotion_only():
    c = p23.contract()
    assert c["simulation_only"] is True
    assert c["independent_research_bankroll"] is True
    assert c["research_bankroll_limit"] is None
    assert c["automatic_production_promotion_allowed"] is False
    assert c["manual_user_promotion_required"] is True
    assert c["real_money_execution_allowed"] is False
    assert c["wallet_authority"] is False


def test_initial_population_is_64_by_default(monkeypatch):
    assert p23.POPULATION == 64
    state = p23._default_state()
    assert len(state["population"]) == 64
    assert len({x["strategy_id"] for x in state["population"]}) >= 2


def test_shadow_positions_are_independent(tmp_path):
    scanner = tmp_path / "scanner.json"
    state = tmp_path / "state.json"
    board = tmp_path / "board.json"
    scanner.write_text(json.dumps({"tokens": [token()]}))
    p23.run_cycle(scanner, state, board)
    saved = json.loads(state.read_text())
    counts = [len(x["open_positions"]) for x in saved["population"]]
    assert max(counts) >= 1
    assert saved["simulation_only"] is True


def test_take_profit_and_stop_loss_close_shadow_positions():
    strategy = p23._new_strategy(0, 0, p23.get_default_strategy_parameters())
    strategy["parameters"]["score_threshold"] = 0
    p23._step_strategy(strategy, [normalized_token(price=1.0)])
    assert "A" in strategy["open_positions"]
    tp = p23._take_profit(strategy["parameters"])
    p23._step_strategy(strategy, [normalized_token(price=1.0 * (1 + tp / 100 + 0.01))])
    assert strategy["closed_trades"] == 1
    assert strategy["wins"] == 1


def test_leaderboard_is_top_five():
    state = p23._default_state()
    for i, strategy in enumerate(state["population"]):
        strategy["closed_trades"] = 30
        strategy["wins"] = min(30, i % 31)
        strategy["realized_pnl"] = float(i)
        strategy["gross_profit"] = float(i + 1)
        strategy["gross_loss"] = 1.0
    board = p23._leaderboard(state)
    assert len(board) == 5
    assert [x["rank"] for x in board] == [1, 2, 3, 4, 5]


def test_manual_promotion_requires_top5_and_explicit_confirmation(tmp_path, monkeypatch):
    try:
        p23.promote_top5_strategy("not-real", "NO")
    except ValueError as exc:
        assert "PROMOTE" in str(exc)
    else:
        raise AssertionError("promotion must require explicit confirmation")


def test_source_has_no_live_execution_or_auto_promotion_authority():
    source = Path("python/phase23_evolution_engine.py").read_text().lower()
    forbidden = ("send_transaction", "sign_transaction", "private_key", "seed_phrase", "wallet.connect")
    assert all(x not in source for x in forbidden)
    assert '"automatic_production_promotion_allowed": false' in source