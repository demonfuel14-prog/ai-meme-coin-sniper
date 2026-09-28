from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from python.storage_paths import data_path
from python.strategy_parameter_registry import (
    merge_strategy_parameters,
    validate_strategy_parameters,
)


PROPOSAL_HISTORY_PATH = data_path(
    "strategy_proposal_history.json"
)

MIN_CLOSED_TRADES = 25


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)


def analyze_performance(summary: dict[str, Any]) -> dict[str, Any]:
    closed_trades_value = summary.get("closed_trades", [])

    if isinstance(closed_trades_value, list):
        closed_trades = len(closed_trades_value)
    else:
        closed_trades = int(closed_trades_value or 0)

    win_rate = _safe_float(summary.get("win_rate"))
    profit_factor = _safe_float(summary.get("profit_factor"))
    total_pnl = _safe_float(summary.get("total_pnl"))
    average_win = _safe_float(summary.get("average_win"))
    average_loss = abs(_safe_float(summary.get("average_loss")))

    ready = closed_trades >= MIN_CLOSED_TRADES

    return {
        "ready": ready,
        "closed_trades": closed_trades,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "total_pnl": total_pnl,
        "average_win": average_win,
        "average_loss": average_loss,
    }


def build_proposal(
    champion_version: str,
    current_score_threshold: int,
    performance: dict[str, Any],
) -> dict[str, Any] | None:

    if not performance["ready"]:
        return None

    changes: dict[str, Any] = {}
    reasons: list[str] = []

    win_rate = performance["win_rate"]
    profit_factor = performance["profit_factor"]
    total_pnl = performance["total_pnl"]

    # Weak profitability:
    # become more selective about which tokens qualify.
    if profit_factor < 1.0 or total_pnl < 0:
        changes["score_threshold"] = min(
            current_score_threshold + 5,
            100,
        )
        reasons.append(
            "Profitability is below target, so test a stricter entry threshold."
        )

    # Very low win rate:
    # apply an additional increase in selectivity.
    if win_rate < 30.0:
        proposed_threshold = changes.get(
            "score_threshold",
            current_score_threshold,
        )

        changes["score_threshold"] = min(
            proposed_threshold + 5,
            100,
        )

        reasons.append(
            "Win rate is below 30%, so test additional entry selectivity."
        )

    if not changes:
        return None

    proposal_id = f"proposal_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"

    return {
        "proposal_id": proposal_id,
        "created_at": _now(),
        "status": "PROPOSED",
        "champion_version": champion_version,
        "proposed_challenger_version": f"{champion_version}_candidate",
        "current_parameters": {
            "score_threshold": current_score_threshold,
        },
        "proposed_parameters": changes,
        "reasons": reasons,
        "evidence": performance,
        "automatic_promotion_allowed": False,
    }

def _proposal_signature(proposal: dict[str, Any]) -> tuple:
    proposed_parameters = proposal.get(
        "proposed_parameters",
        {},
    )

    return (
        proposal.get("champion_version"),
        tuple(sorted(proposed_parameters.items())),
    )

def active_proposal_exists(
    champion_version: str,
) -> bool:
    history = _load_json(
        PROPOSAL_HISTORY_PATH,
        [],
    )

    if not isinstance(history, list):
        return False

    for existing in history:
        if not isinstance(existing, dict):
            continue

        if (
            existing.get("champion_version") == champion_version
            and existing.get("status") in {
                "PROPOSED",
                "TESTING",
                "ACCEPTED_PENDING_PROMOTION",
            }
        ):
            return True

    return False

def proposal_already_exists(
    proposal: dict[str, Any],
) -> bool:
    history = _load_json(
        PROPOSAL_HISTORY_PATH,
        [],
    )

    if not isinstance(history, list):
        return False

    new_signature = _proposal_signature(proposal)

    for existing in history:
        if not isinstance(existing, dict):
            continue

        if existing.get("status") not in {
            "PROPOSED",
            "TESTING",
            "ACCEPTED_PENDING_PROMOTION",
        }:
            continue

        if _proposal_signature(existing) == new_signature:
            return True

    return False

def save_proposal(
    proposal: dict[str, Any],
) -> bool:
    current_parameters = proposal.get(
        "current_parameters",
        {},
    )

    proposed_parameters = proposal.get(
        "proposed_parameters",
        {},
    )

    validate_strategy_parameters(
        current_parameters,
        require_all=True,
    )

    merge_strategy_parameters(
        current_parameters,
        proposed_parameters,
    )

    history = _load_json(
        PROPOSAL_HISTORY_PATH,
        [],
    )

    if not isinstance(history, list):
        history = []

    if proposal_already_exists(proposal):
        return False

    history.append(proposal)

    _save_json(
        PROPOSAL_HISTORY_PATH,
        history,
    )

    return True


def propose_strategy(
    champion_version: str,
    current_score_threshold: int,
    paper_summary: dict[str, Any],
) -> dict[str, Any] | None:

    if active_proposal_exists(champion_version):
        return None

    performance = analyze_performance(paper_summary)

    proposal = build_proposal(
        champion_version=champion_version,
        current_score_threshold=current_score_threshold,
        performance=performance,
    )

    if proposal is None:
        return None

    saved = save_proposal(proposal)

    if not saved:
        return None

    return proposal