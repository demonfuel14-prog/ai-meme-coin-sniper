from python.foundry_strategy_store import upsert_strategy
from python.foundry_strategy_hq import build_strategy_hq_snapshot

def test_strategy_hq_exposes_foundry_sections(tmp_path):
    p=tmp_path/'s.json'; upsert_strategy(p,'x',genome={'a':1},evidence_fingerprint='e'); d=build_strategy_hq_snapshot(p); assert d['strategy_count']==1 and 'Strategy Store' in d['sections'] and d['automatic_champion_switching'] is False


def test_strategy_hq_prioritizes_candidates_with_completed_trades(tmp_path):
    p = tmp_path / "s.json"
    for index in range(6):
        sid = f"candidate_{index}"
        upsert_strategy(
            p,
            sid,
            genome={"a": index},
            evidence_fingerprint=f"e{index}",
            status="PROMISING",
        )

    # Store helper intentionally owns schema writes; patch the persisted test
    # fixture to model live research performance exactly as Strategy HQ reads it.
    import json
    data = json.loads(p.read_text(encoding="utf-8"))
    for index in range(6):
        data["strategies"][f"candidate_{index}"]["performance"] = {
            "executed_trades": 0,
            "expectancy_usd": 0.0,
            "profit_factor": None,
        }
    data["strategies"]["candidate_0"]["performance"] = {
        "executed_trades": 2,
        "expectancy_usd": -1.0,
        "profit_factor": 0.5,
    }
    data["strategies"]["candidate_1"]["performance"] = {
        "executed_trades": 1,
        "expectancy_usd": -2.0,
        "profit_factor": 0.2,
    }
    p.write_text(json.dumps(data), encoding="utf-8")

    snapshot = build_strategy_hq_snapshot(p)
    shown = snapshot["top_candidates"]
    assert [row["strategy_id"] for row in shown[:2]] == [
        "candidate_0",
        "candidate_1",
    ]
    assert all(
        int((row.get("performance") or {}).get("executed_trades") or 0) > 0
        for row in shown[:2]
    )


def test_strategy_hq_excludes_terminal_measured_strategies_from_top5(tmp_path):
    import json

    p = tmp_path / "s.json"
    for sid, status in (
        ("active", "VALIDATION"),
        ("rejected", "REJECTED"),
        ("archived", "ARCHIVED"),
    ):
        upsert_strategy(
            p,
            sid,
            genome={"a": sid},
            evidence_fingerprint="e-" + sid,
            status=status,
        )

    data = json.loads(p.read_text(encoding="utf-8"))
    for sid, pnl in (("active", 10.0), ("rejected", 999.0), ("archived", 888.0)):
        data["strategies"][sid]["performance"] = {
            "executed_trades": 5,
            "wins": 5,
            "losses": 0,
            "breakeven": 0,
            "total_fees_usd": 1.0,
            "total_net_pnl_usd": pnl,
            "expectancy_usd": pnl / 5,
            "profit_factor": 999999.0,
        }
    p.write_text(json.dumps(data), encoding="utf-8")

    shown = build_strategy_hq_snapshot(p)["top_candidates"]
    assert [row["strategy_id"] for row in shown] == ["active"]
