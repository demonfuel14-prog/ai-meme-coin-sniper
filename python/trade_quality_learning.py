from __future__ import annotations

import copy
import itertools
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from python.learning_dataset import build_learning_row
from python.storage_paths import data_path


VERSION = "phase24_trade_quality_learning_v1"
SCHEMA_VERSION = "phase24_trade_quality_evidence_v1"

EVIDENCE_PATH = data_path(
    "trade_quality_learning_evidence.json"
)

PAPER_HISTORY_PATH = data_path(
    "paper_trade_history.json"
)

MIN_PATTERN_SAMPLES = 3

RESEARCH_ONLY = True
SIMULATION_ONLY = True
CONTROLS_PRODUCTION_ENTRIES = False
CONTROLS_PRODUCTION_POSITION_SIZE = False
CONTROLS_PRODUCTION_EXITS = False
MUTATES_EXISTING_PAPER_HISTORY = False
PRODUCTION_CHAMPION_MUTATION_ALLOWED = False
AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED = False
LIVE_EXECUTION_ALLOWED = False


def _now() -> str:
    return datetime.now(
        timezone.utc
    ).isoformat()


def _number(value: Any) -> float | None:
    try:
        if value is None:
            return None

        result = float(value)

        if not math.isfinite(result):
            return None

        return result

    except (TypeError, ValueError):
        return None


def _empty_store() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "version": VERSION,
        "entries": [],
    }


def load_evidence(
    path: Path = EVIDENCE_PATH,
) -> dict[str, Any]:
    path = Path(path)

    if not path.exists():
        return _empty_store()

    try:
        payload = json.loads(
            path.read_text(
                encoding="utf-8"
            )
        )
    except (
        OSError,
        json.JSONDecodeError,
    ):
        return _empty_store()

    if not isinstance(payload, dict):
        return _empty_store()

    entries = payload.get("entries")

    if not isinstance(entries, list):
        entries = []

    return {
        "schema_version": SCHEMA_VERSION,
        "version": VERSION,
        "entries": [
            row
            for row in entries
            if isinstance(row, dict)
        ],
    }


def _save_evidence(
    store: dict[str, Any],
    path: Path,
) -> None:
    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    temporary.write_text(
        json.dumps(
            store,
            indent=2,
            default=str,
        )
        + "\n",
        encoding="utf-8",
    )

    os.replace(
        temporary,
        path,
    )


def _entry_key(
    row: dict[str, Any],
) -> str | None:
    execution_id = row.get(
        "entry_execution_id"
    )

    if execution_id:
        return (
            "execution:"
            + str(execution_id)
        )

    address = row.get("address")
    opened_at = row.get("opened_at")

    if address and opened_at:
        return (
            "fallback:"
            + str(address)
            + "|"
            + str(opened_at)
            + "|"
            + str(
                row.get(
                    "strategy_version"
                )
                or ""
            )
        )

    return None


def _find_address_row(
    payload: Any,
    address: str,
) -> dict[str, Any] | None:
    if isinstance(payload, dict):
        candidate_address = str(
            payload.get("address")
            or payload.get(
                "token_address"
            )
            or ""
        )

        if candidate_address == address:
            return copy.deepcopy(payload)

        for value in payload.values():
            found = _find_address_row(
                value,
                address,
            )

            if found is not None:
                return found

    elif isinstance(payload, list):
        for value in payload:
            found = _find_address_row(
                value,
                address,
            )

            if found is not None:
                return found

    return None


def _safe_provider(
    function,
) -> dict[str, Any]:
    try:
        payload = function()

        if isinstance(
            payload,
            (dict, list),
        ):
            return payload

        return {
            "status": "unavailable",
            "reason":
                "provider_returned_non_collection",
        }

    except Exception as error:
        return {
            "status": "unavailable",
            "error": (
                f"{type(error).__name__}: "
                f"{error}"
            ),
        }


def _provider_payloads() -> dict[str, Any]:
    from python.multi_timeframe_momentum import (
        status as momentum_status,
    )

    from python.liquidity_quality_intelligence import (
        status as liquidity_status,
    )

    from python.entry_confirmation_engine import (
        status as confirmation_status,
    )

    from python.market_regime_intelligence import (
        status as regime_status,
    )

    # Add-On 5's actual public provider.
    from python.token_risk_intelligence import (
        build_token_risk_intelligence,
    )

    from python.setup_specific_position_sizing import (
        status as sizing_status,
    )

    return {
        "multi_timeframe_momentum":
            _safe_provider(
                momentum_status
            ),
        "liquidity_quality":
            _safe_provider(
                liquidity_status
            ),
        "entry_confirmation":
            _safe_provider(
                confirmation_status
            ),
        "market_regime":
            _safe_provider(
                regime_status
            ),
        "token_risk":
            _safe_provider(
                build_token_risk_intelligence
            ),
        "setup_specific_position_sizing":
            _safe_provider(
                sizing_status
            ),
    }


def build_entry_feature_state(
    token: dict[str, Any],
    provider_payloads:
        dict[str, Any] | None = None,
) -> dict[str, Any]:
    address = str(
        token.get("address")
        or ""
    )

    payloads = (
        provider_payloads
        if provider_payloads is not None
        else _provider_payloads()
    )

    intelligence = {}
    availability = {}

    for key, payload in payloads.items():
        row = (
            _find_address_row(
                payload,
                address,
            )
            if address
            else None
        )

        intelligence[key] = row
        availability[key] = (
            row is not None
        )

    return {
        "captured_at": _now(),
        "raw_market": {
            "address":
                token.get("address"),
            "name":
                token.get("name"),
            "symbol":
                token.get("symbol"),
            "score":
                token.get("score"),
            "price":
                token.get("price"),
            "liquidity":
                token.get("liquidity"),
            "liquidity_usd":
                token.get(
                    "liquidity_usd"
                ),
            "volume_24h":
                token.get("volume_24h"),
            "volume_24h_usd":
                token.get(
                    "volume_24h_usd"
                ),
            "buys":
                token.get("buys"),
            "sells":
                token.get("sells"),
            "transactions":
                token.get(
                    "transactions"
                ),
        },
        "intelligence": intelligence,
        "feature_availability":
            availability,
    }


def record_entry_evidence(
    position: dict[str, Any],
    token: dict[str, Any],
    path: Path = EVIDENCE_PATH,
    provider_payloads:
        dict[str, Any] | None = None,
) -> dict[str, Any]:
    key = _entry_key(position)

    if key is None:
        return {
            "recorded": False,
            "reason":
                "missing_entry_identity",
        }

    token_snapshot = copy.deepcopy(
        token
    )

    if token_snapshot.get("score") is None:
        token_snapshot["score"] = (
            position.get(
                "score_at_entry"
            )
            if position.get(
                "score_at_entry"
            )
            is not None
            else position.get("score")
        )

    store = load_evidence(path)

    if any(
        row.get("entry_key") == key
        for row in store["entries"]
    ):
        return {
            "recorded": False,
            "reason":
                "already_recorded",
            "entry_key": key,
        }

    row = {
        "entry_key": key,
        "entry_execution_id":
            position.get(
                "entry_execution_id"
            ),
        "address":
            position.get("address"),
        "symbol":
            position.get("symbol"),
        "strategy_version":
            position.get(
                "strategy_version"
            ),
        "opened_at":
            position.get("opened_at"),
        "entry_position": {
            "score_at_entry":
                position.get(
                    "score_at_entry"
                ),
            "entry_price":
                position.get(
                    "entry_price"
                ),
            "market_price_at_signal":
                position.get(
                    "market_price_at_signal"
                ),
            "entry_filled_usd":
                position.get(
                    "entry_filled_usd"
                ),
            "entry_fees_usd":
                position.get(
                    "entry_fees_usd"
                ),
            "entry_slippage_pct":
                position.get(
                    "entry_slippage_pct"
                ),
            "entry_latency_ms":
                position.get(
                    "entry_latency_ms"
                ),
            "initial_cost_basis_usd":
                position.get(
                    "initial_cost_basis_usd"
                ),
        },
        "feature_state":
            build_entry_feature_state(
                token_snapshot,
                provider_payloads,
            ),
    }

    store["entries"].append(row)

    _save_evidence(
        store,
        Path(path),
    )

    return {
        "recorded": True,
        "entry_key": key,
    }


def should_capture_history(
    history_path: Path | str,
) -> bool:
    try:
        return (
            Path(history_path).resolve()
            ==
            Path(
                PAPER_HISTORY_PATH
            ).resolve()
        )
    except OSError:
        return False


def record_entry_evidence_for_history(
    history_path: Path | str,
    position: dict[str, Any],
    token: dict[str, Any],
    provider_payloads:
        dict[str, Any] | None = None,
) -> dict[str, Any]:
    # Never allow normal pytest runs to create
    # production-style runtime evidence.
    if os.environ.get(
        "PYTEST_CURRENT_TEST"
    ):
        return {
            "recorded": False,
            "reason": "pytest_guard",
        }

    if not should_capture_history(
        history_path
    ):
        return {
            "recorded": False,
            "reason":
                "noncanonical_history",
        }

    return record_entry_evidence(
        position,
        token,
        provider_payloads=provider_payloads,
    )


def _load_closed_trades(
    path: Path,
) -> list[dict[str, Any]]:
    try:
        payload = json.loads(
            Path(path).read_text(
                encoding="utf-8"
            )
        )
    except (
        OSError,
        json.JSONDecodeError,
    ):
        return []

    if not isinstance(payload, dict):
        return []

    return [
        trade
        for trade in payload.get(
            "closed_trades",
            [],
        )
        if isinstance(trade, dict)
    ]


def link_closed_outcomes(
    entries: list[dict[str, Any]],
    closed_trades:
        list[dict[str, Any]],
) -> tuple[
    list[dict[str, Any]],
    dict[str, int],
]:
    trade_map = {}

    for trade in closed_trades:
        key = _entry_key(trade)

        if key is not None:
            trade_map[key] = trade

    linked = []

    for source in entries:
        row = copy.deepcopy(source)

        trade = trade_map.get(
            row.get("entry_key")
        )

        if trade is None:
            row["outcome"] = None
            linked.append(row)
            continue

        learning_row = (
            build_learning_row(trade)
        )

        labels = learning_row.get(
            "labels",
            {},
        )

        row["outcome"] = {
            "closed_at":
                trade.get("closed_at"),
            "outcome":
                labels.get("outcome"),
            "exit_reason":
                labels.get(
                    "exit_reason"
                ),
            "after_fee_pnl_usd":
                labels.get(
                    "realized_pnl_usd"
                ),
            "after_fee_return_pct":
                labels.get(
                    "realized_pnl_pct"
                ),
            "execution_outcome":
                learning_row.get(
                    "execution_outcome"
                ),
        }

        linked.append(row)

    linked_count = sum(
        1
        for row in linked
        if isinstance(
            row.get("outcome"),
            dict,
        )
    )

    return (
        linked,
        {
            "linked": linked_count,
            "unmatched_entries":
                len(linked)
                - linked_count,
            "closed_trades":
                len(closed_trades),
        },
    )


def _first(
    row: Any,
    names: tuple[str, ...],
) -> Any:
    if not isinstance(row, dict):
        return None

    for name in names:
        value = row.get(name)

        if value not in (
            None,
            "",
        ):
            return value

    return None


def _score_band(
    value: Any,
) -> str | None:
    score = _number(value)

    if score is None:
        return None

    if score >= 80:
        return "80+"

    if score >= 70:
        return "70-79"

    if score >= 60:
        return "60-69"

    return "<60"


def _pattern_values(
    entry: dict[str, Any],
) -> dict[str, str]:
    state = entry.get(
        "feature_state",
        {},
    )

    raw = state.get(
        "raw_market",
        {},
    )

    intelligence = state.get(
        "intelligence",
        {},
    )

    momentum = intelligence.get(
        "multi_timeframe_momentum"