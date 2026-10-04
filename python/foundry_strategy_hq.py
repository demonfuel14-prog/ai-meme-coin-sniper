from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from python.foundry_strategy_store import load_store
from python.foundry_strategy_genome import build_search_space_registry

VERSION = "phase24_foundry_strategy_hq_v5"

_STAGE_RANK = {
    "QUALIFIED": 4,
    "SEALED_TESTING": 3,
    "VALIDATION": 2,
    "PROMISING": 1,
}


def _candidate_rank(strategy: dict[str, Any]) -> tuple:
    qualification = strategy.get("qualification") or {}
    performance = strategy.get("performance") or {}
    wins = int(performance.get("wins") or 0)
    losses = int(performance.get("losses") or 0)
    decided = wins + losses
    decided_win_rate = (wins / decided * 100.0) if decided else 0.0
    return (
        float(performance.get("total_net_pnl_usd") or 0.0),
        decided_win_rate,
        float(performance.get("expectancy_usd") or 0),
        float(performance.get("profit_factor") or 0),
        int(performance.get("executed_trades") or 0),
        _STAGE_RANK.get(str(strategy.get("status") or ""), 0),
        int(performance.get("independent_opportunities") or qualification.get("independent_opportunities") or 0),
        float(qualification.get("score") or 0),
        str(strategy.get("strategy_id") or ""),
    )


def build_strategy_hq_snapshot(store_path: Path | str | None = None) -> dict[str, Any]:
    if store_path is None:
        try:
            from python.storage_paths import data_path
            store_path = data_path("foundry_strategy_store.json")
        except Exception:
            store_path = Path("data/foundry_strategy_store.json")

    data = load_store(Path(store_path))
    strategies = list(data.get("strategies", {}).values())
    counts = Counter(str(x.get("status") or "UNKNOWN") for x in strategies)

    active = [
        x for x in strategies
        if str(x.get("status") or "") in _STAGE_RANK
    ]
    active.sort(key=_candidate_rank, reverse=True)

    # Strategy HQ is a measured-performance leaderboard, not merely a view
    # of the newest generation. Generation rollover can make every current
    # PROMISING candidate temporarily zero-trade; replacing proven rows with
    # zero placeholders made the Top 5 appear broken. Keep the strongest
    # measured strategies from the persistent Strategy Store visible while
    # the new generation gathers evidence. Status remains visible on each row,
    # and the promotion surface below remains QUALIFIED-only.
    def _has_financial_evidence(strategy: dict[str, Any]) -> bool:
        performance = strategy.get("performance") or {}
        executed = int(performance.get("executed_trades") or 0)
        wins = int(performance.get("wins") or 0)
        losses = int(performance.get("losses") or 0)
        fees = float(performance.get("total_fees_usd") or 0.0)
        pnl = float(performance.get("total_net_pnl_usd") or 0.0)
        profit_factor = performance.get("profit_factor")
        # Legacy/null-normalized outcomes can claim many executed trades while
        # carrying no financial result at all. Those are not measured trading
        # evidence and must not occupy a Top-5 slot.
        return (
            executed > 0
            and (
                wins > 0
                or losses > 0
                or fees > 0.0
                or abs(pnl) > 1e-12
                or profit_factor is not None
            )
        )

    measured = [
        x for x in strategies
        if str(x.get("status") or "") in _STAGE_RANK
        and _has_financial_evidence(x)
    ]
    measured.sort(key=_candidate_rank, reverse=True)
    top_candidates = measured[:5]

    # Publish one explicit display contract so the dashboard cannot silently
    # fall back to zero because a presentation field name differs from the
    # canonical performance schema.
    for row in top_candidates:
        performance = row.get("performance") or {}
        wins = int(performance.get("wins") or 0)
        losses = int(performance.get("losses") or 0)
        breakeven = int(performance.get("breakeven") or 0)
        decided = wins + losses
        decided_win_rate = (wins / decided * 100.0) if decided else 0.0
        row["leaderboard_metrics"] = {
            "executed_trades": int(performance.get("executed_trades") or 0),
            "wins": wins,
            "losses": losses,
            "breakeven": breakeven,
            "win_rate_pct": decided_win_rate,
            "fees_paid_usd": float(performance.get("total_fees_usd") or 0.0),
            "realized_pnl_usd": float(performance.get("total_net_pnl_usd") or 0.0),
            "profit_factor": performance.get("profit_factor"),
            "expectancy_usd": float(performance.get("expectancy_usd") or 0.0),
        }
        qualification = row.get("qualification") or {}
        row["qualification_metrics"] = {
            "independent_opportunities": int(qualification.get("independent_opportunities") or 0),
            "executed_trades": int(qualification.get("executed_trades") or 0),
            "expectancy_usd": float(qualification.get("expectancy_usd") or 0.0),
            "profit_factor": qualification.get("profit_factor"),
            "max_drawdown_pct": float(qualification.get("max_drawdown_pct") or 0.0),
            "consistency_score": float(qualification.get("consistency_score") or 0.0),
            "walk_forward_pass_rate": float(qualification.get("walk_forward_pass_rate") or 0.0),
            "sealed_forward_opportunities": int(qualification.get("sealed_forward_opportunities") or 0),
            "sealed_forward_pass": bool(qualification.get("sealed_forward_pass", False)),
            "stress_pass_rate": float(qualification.get("stress_pass_rate") or 0.0),
            "parameter_robustness": float(qualification.get("parameter_robustness") or 0.0),
            "failures": list(qualification.get("failures") or []),
            "qualified": bool(qualification.get("qualified", False)),
        }

    qualified = [
        x for x in strategies
        if x.get("status") == "QUALIFIED"
    ]
    qualified.sort(key=_candidate_rank, reverse=True)

    return {
        "version": VERSION,
        "status": "READY",
        "research_only": True,
        "automatic_champion_switching": False,
        "strategy_count": len(strategies),
        "evolvable_variable_count": len(build_search_space_registry().dimensions),
        "lifecycle_counts": dict(counts),
        # Live watch list: strongest candidates remain visible while advancing
        # PROMISING -> VALIDATION -> SEALED_TESTING -> QUALIFIED.
        "top_candidates": top_candidates,
        # Keep the promotion surface qualified-only.
        "top_discoveries": qualified[:10],
        "sections": [
            "Foundry Command Center", "Research Labs", "Top Discoveries",
            "Champion vs Candidates", "Exit Intelligence Lab",
            "Market & Coin Intelligence", "Strategy Store",
            "Research Evidence", "System Health",
        ],
        "phase23_historical_evidence_preserved": True,
    }
