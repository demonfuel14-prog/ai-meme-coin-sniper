from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from python.storage_paths import data_path
from python.strategy_candidate_generator import (
    generate_strategy_candidates,
)
from python.strategy_parameter_registry import (
    StrategyParameterValidationError,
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


def _validated_candidate(
    current_parameters: dict[str, Any],
    candidate: dict[str, Any],
) -> tuple[
    dict[str, Any],
    dict[str, Any],
]:
    """Validate that candidate is one safe adjacent registry candidate."""

    current = validate_strategy_parameters(
        current_parameters,
        require_all=True,
    )

    if not isinstance(candidate, dict):
        raise StrategyParameterValidationError(
            "Strategy candidate must be a dictionary."
        )

    valid_candidates = (
        generate_strategy_candidates(
            current
        )
    )

    for valid_candidate in valid_candidates:
        if candidate == valid_candidate:
            return (
                current,
                valid_candidate,
            )

    raise StrategyParameterValidationError(
        "Strategy candidate is not a valid "
        "one-step candidate for the current "
        "Champion parameters."
    )


def build_proposal(
    champion_version: str,
    current_parameters: dict[str, Any],
    performance: dict[str, Any],
    candidate: dict[str, Any],
) -> dict[str, Any] | None:
    """Build a proposal for one validated Challenger candidate.

    Proposal construction does not decide that a parameter change
    is better. It packages one already-generated safe candidate for
    Challenger testing when minimum performance evidence is ready.
    """

    if not performance["ready"]:
        return None

    (
        validated_current,
        validated_candidate,
    ) = _validated_candidate(
        current_parameters,
        candidate,
    )

    changes = dict(
        validated_candidate["changes"]
    )

    changed_parameter = (
        validated_candidate[
            "changed_parameter"
        ]
    )

    direction = validated_candidate[
        "direction"
    ]

    previous_value = (
        validated_candidate[
            "previous_value"
        ]
    )

    proposed_value = (
        validated_candidate[
            "proposed_value"
        ]
    )

    reason = (
        "Test one safe registry-adjacent "
        f"{direction} for {changed_parameter}: "
        f"{previous_value} -> {proposed_value}."
    )

    proposal_id = (
        "proposal_"
        + datetime.now(
            timezone.utc
        ).strftime(
            "%Y%m%d_%H%M%S"
        )
    )

    return {
        "proposal_id": proposal_id,
        "created_at": _now(),
        "status": "PROPOSED",
        "champion_version": champion_version,
        "proposed_challenger_version": (
            f"{champion_version}_candidate"
        ),
        "current_parameters": dict(
            validated_current
        ),
        "proposed_parameters": changes,
        "reasons": [reason],
        "evidence": dict(performance),
        "candidate_id": (
            validated_candidate[
                "candidate_id"
            ]
        ),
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
    current_parameters: dict[str, Any],
    paper_summary: dict[str, Any],
    candidate: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Create and persist one safe Challenger proposal.

    An explicit candidate may change any Challenger-testable
    registered parameter.

    Without an explicit candidate, the legacy automatic behavior
    remains conservative: weak performance may propose only one
    adjacent increase to score_threshold. Exit parameters are not
    guessed automatically from aggregate performance.
    """

    if active_proposal_exists(
        champion_version
    ):
        return None

    performance = analyze_performance(
        paper_summary
    )

    if not performance["ready"]:
        return None

    selected_candidate = candidate

    if selected_candidate is None:
        weak_performance = (
            performance["profit_factor"] < 1.0
            or performance["total_pnl"] < 0
            or performance["win_rate"] < 30.0
        )

        if not weak_performance:
            return None

        candidates = (
            generate_strategy_candidates(
                current_parameters
            )
        )

        selected_candidate = next(
            (
                item
                for item in candidates
                if (
                    item[
                        "changed_parameter"
                    ]
                    == "score_threshold"
                    and item["direction"]
                    == "increase"
                )
            ),
            None,
        )

        if selected_candidate is None:
            return None

    proposal = build_proposal(
        champion_version=champion_version,
        current_parameters=current_parameters,
        performance=performance,
        candidate=selected_candidate,
    )

    if proposal is None:
        return None

    saved = save_proposal(
        proposal
    )

    if not saved:
        return None

    return proposal
