from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from python.foundry_strategy_store import load_store
from python.foundry_strategy_genome import build_search_space_registry

VERSION = "phase24_foundry_strategy_hq_v2"

_STAGE_RANK = {
    "QUALIFIED": 4,
    "SEALED_TESTING": 3,
    "VALIDATION": 2,
    "PROMISING": 1,
}


def _candidate_rank(strategy: dict[str, Any]) -> tuple:
    qualification = strategy.get("qualification") or {}
    performance = strategy.get("performance") or {}
    return (
        _STAGE_RANK.get(str(strategy.get("status") or ""), 0),
        int(performance.get("executed_trades") or 0),
        float(performance.get("expectancy_usd") or 0),
        float(performance.get("profit_factor") or 0),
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

    # The command-center watch list should show strategies that are actually
    # producing executable research evidence, not four zero-trade placeholders
    # beside one active candidate. Prefer candidates with completed simulated
    # trades; fill any remaining slots from the ordinary lifecycle ranking.
    trading = [
        x for x in active
        if int((x.get("performance") or {}).get("executed_trades") or 0) > 0
    ]
    non_trading = [
        x for x in active
        if int((x.get("performance") or {}).get("executed_trades") or 0) <= 0
    ]
    trading.sort(key=_candidate_rank, reverse=True)
    non_trading.sort(key=_candidate_rank, reverse=True)
    top_candidates = (trading + non_trading)[:5]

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
