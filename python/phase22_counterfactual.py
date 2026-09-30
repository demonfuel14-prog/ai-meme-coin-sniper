from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from python.storage_paths import data_path


VERSION = "phase22_counterfactual_v1"

DEFAULT_STATE_PATH = data_path(
    "phase22_counterfactual_state.json"
)

MAX_RECORDS = 25_000


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _float(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None

    if result <= 0:
        return None

    return result


def _int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _default_state() -> dict[str, Any]:
    return {
        "version": VERSION,
        "simulation_only": True,
        "production_champion_mutation_allowed": False,
        "automatic_production_promotion_allowed": False,
        "live_execution_allowed": False,
        "total_rejected_candidates_recorded": 0,
        "resolved_would_win": 0,
        "resolved_would_lose": 0,
        "pending": 0,
        "seen_addresses": [],
        "records": [],
        "last_scan_at": None,
    }


def load_state(
    path: str | Path = DEFAULT_STATE_PATH,
) -> dict[str, Any]:
    path = Path(path)

    if not path.exists():
        return _default_state()

    try:
        payload = json.loads(
            path.read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError):
        return _default_state()

    if not isinstance(payload, dict):
        return _default_state()

    state = _default_state()
    state.update(payload)

    if not isinstance(state.get("records"), list):
        state["records"] = []

    if not isinstance(state.get("seen_addresses"), list):
        state["seen_addresses"] = []

    return state


def _atomic_write(
    path: str | Path,
    payload: dict[str, Any],
) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary = tempfile.mkstemp(
        prefix=path.name + ".",
        suffix=".tmp",
        dir=str(path.parent),
    )

    try:
        with os.fdopen(
            fd,
            "w",
            encoding="utf-8",
        ) as handle:
            json.dump(
                payload,
                handle,
                indent=2,
                sort_keys=True,
            )
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temporary, path)

    finally:
        try:
            if os.path.exists(temporary):
                os.unlink(temporary)
        except OSError:
            pass


def rejection_reasons(
    token: dict[str, Any],
    score_threshold: int,
) -> list[str]:
    score = _int(token.get("score"))
    volume = _float(
        token.get(
            "volume_24h",
            token.get("volume24hUsd"),
        )
    ) or 0.0

    buys = _int(
        token.get(
            "buys",
            token.get("buys24h"),
        )
    )

    sells = _int(
        token.get(
            "sells",
            token.get("sells24h"),
        )
    )

    transactions = _int(
        token.get(
            "transactions",
            token.get("transactions24h"),
        )
    )

    if transactions <= 0:
        transactions = buys + sells

    reasons: list[str] = []

    if transactions > 20_000:
        reasons.append(
            "extreme_transaction_activity"
        )

    if 100_000 <= volume < 250_000:
        reasons.append(
            "excluded_volume_band"
        )

    if (
        sells > 0
        and buys < sells * 1.10
    ):
        reasons.append(
            "insufficient_buy_pressure"
        )

    if score < int(score_threshold):
        reasons.append(
            "score_below_threshold"
        )

    if not reasons:
        reasons.append(
            "strategy_rejected"
        )

    return reasons


def _recalculate_summary(
    state: dict[str, Any],
) -> None:
    records = state["records"]

    state["total_rejected_candidates_recorded"] = (
        len(records)
    )

    state["resolved_would_win"] = sum(
        item.get("outcome") == "would_win"
        for item in records
    )

    state["resolved_would_lose"] = sum(
        item.get("outcome") == "would_lose"
        for item in records
    )

    state["pending"] = sum(
        item.get("outcome") == "pending"
        for item in records
    )


def _update_pending_records(
    state: dict[str, Any],
    current_prices: dict[str, float],
    observed_at: str,
) -> int:
    resolved = 0

    for record in state["records"]:
        if record.get("outcome") != "pending":
            continue

        address = str(
            record.get("address") or ""
        )

        if not address:
            continue

        price = current_prices.get(address)

        if price is None:
            continue

        record["future_observations"] = (
            _int(
                record.get(
                    "future_observations",
                    0,
                )
            )
            + 1
        )

        record["last_observed_at"] = (
            observed_at
        )

        old_min = _float(
            record.get("minimum_observed_price")
        )

        old_max = _float(
            record.get("maximum_observed_price")
        )

        record["minimum_observed_price"] = (
            price
            if old_min is None
            else min(old_min, price)
        )

        record["maximum_observed_price"] = (
            price
            if old_max is None
            else max(old_max, price)
        )

        target = _float(
            record.get(
                "counterfactual_take_profit_price"
            )
        )

        stop = _float(
            record.get(
                "counterfactual_stop_loss_price"
            )
        )

        if target is not None and price >= target:
            record["outcome"] = "would_win"
            record["resolved_at"] = observed_at
            record["resolution_price"] = price
            record["resolution_reason"] = (
                "take_profit_observed"
            )
            resolved += 1

        elif stop is not None and price <= stop:
            record["outcome"] = "would_lose"
            record["resolved_at"] = observed_at
            record["resolution_price"] = price
            record["resolution_reason"] = (
                "stop_loss_observed"
            )
            resolved += 1

    return resolved


def record_scan(
    tokens: Iterable[dict[str, Any]],
    *,
    score_threshold: int,
    stop_loss_pct: float,
    take_profit_pct: float,
    path: str | Path = DEFAULT_STATE_PATH,
    observed_at: str | None = None,
) -> dict[str, Any]:
    """
    Record rejected scanner candidates without changing
    any trading decision.

    Existing pending rejected candidates are observed again
    when the same address appears in a later scanner cycle.

    This dataset is research-only.
    """

    observed_at = observed_at or _now()
    token_list = [
        token
        for token in tokens
        if isinstance(token, dict)
    ]

    state = load_state(path)

    current_prices: dict[str, float] = {}

    for token in token_list:
        address = str(
            token.get("address") or ""
        ).strip()

        price = _float(token.get("price"))

        if address and price is not None:
            current_prices[address] = price

    resolved_this_scan = _update_pending_records(
        state,
        current_prices,
        observed_at,
    )

    seen = set(
        str(address)
        for address in state.get(
            "seen_addresses",
            [],
        )
        if address
    )

    added = 0

    for token in token_list:
        address = str(
            token.get("address") or ""
        ).strip()

        if not address:
            continue

        price = _float(token.get("price"))

        if price is None:
            continue

        score = _int(token.get("score"))

        passed = (
            score >= int(score_threshold)
        )

        # Counterfactual Step 1 records rejected
        # opportunities only. Passing tokens continue
        # through the normal paper-trading system.
        if passed:
            continue

        # One independent counterfactual entry per
        # token address prevents repeated scans from
        # artificially inflating the sample size.
        if address in seen:
            continue

        liquidity = _float(
            token.get(
                "liquidity",
                token.get("liquidityUsd"),
            )
        )

        volume = _float(
            token.get(
                "volume_24h",
                token.get("volume24hUsd"),
            )
        )

        buys = _int(
            token.get(
                "buys",
                token.get("buys24h"),
            )
        )

        sells = _int(
            token.get(
                "sells",
                token.get("sells24h"),
            )
        )

        transactions = _int(
            token.get(
                "transactions",
                token.get(
                    "transactions24h",
                ),
            )
        )

        if transactions <= 0:
            transactions = buys + sells

        stop_price = (
            price
            * (
                1.0
                - float(stop_loss_pct)
                / 100.0
            )
        )

        target_price = (
            price
            * (
                1.0
                + float(take_profit_pct)
                / 100.0
            )
        )

        record = {
            "version": VERSION,
            "research_only": True,
            "observed_at": observed_at,
            "address": address,
            "name": token.get("name"),
            "symbol": token.get("symbol"),
            "entry_reference_price": price,
            "liquidity_usd": liquidity,
            "volume_24h_usd": volume,
            "buys_24h": buys,
            "sells_24h": sells,
            "transactions_24h": transactions,
            "score": score,
            "score_threshold": (
                int(score_threshold)
            ),
            "rejected": True,
            "rejection_reasons": (
                rejection_reasons(
                    token,
                    score_threshold,
                )
            ),
            "counterfactual_stop_loss_pct": (
                float(stop_loss_pct)
            ),
            "counterfactual_take_profit_pct": (
                float(take_profit_pct)
            ),
            "counterfactual_stop_loss_price": (
                stop_price
            ),
            "counterfactual_take_profit_price": (
                target_price
            ),
            "minimum_observed_price": price,
            "maximum_observed_price": price,
            "future_observations": 0,
            "last_observed_at": observed_at,
            "outcome": "pending",
            "resolved_at": None,
            "resolution_price": None,
            "resolution_reason": None,
        }

        state["records"].append(record)
        seen.add(address)
        added += 1

    if len(state["records"]) > MAX_RECORDS:
        state["records"] = (
            state["records"][-MAX_RECORDS:]
        )

        seen = {
            str(item.get("address"))
            for item in state["records"]
            if item.get("address")
        }

    state["seen_addresses"] = sorted(seen)
    state["last_scan_at"] = observed_at

    _recalculate_summary(state)
    _atomic_write(path, state)

    return {
        "version": VERSION,
        "simulation_only": True,
        "added": added,
        "resolved_this_scan": resolved_this_scan,
        "total": state[
            "total_rejected_candidates_recorded"
        ],
        "would_win": state[
            "resolved_would_win"
        ],
        "would_lose": state[
            "resolved_would_lose"
        ],
        "pending": state["pending"],
    }


def status(
    path: str | Path = DEFAULT_STATE_PATH,
) -> dict[str, Any]:
    state = load_state(path)
    _recalculate_summary(state)

    resolved = (
        state["resolved_would_win"]
        + state["resolved_would_lose"]
    )

    counterfactual_win_rate = (
        (
            state["resolved_would_win"]
            / resolved
        )
        * 100.0
        if resolved
        else None
    )

    return {
        "version": VERSION,
        "simulation_only": True,
        "production_champion_mutation_allowed": False,
        "automatic_production_promotion_allowed": False,
        "live_execution_allowed": False,
        "total_rejected_candidates_recorded": (
            state[
                "total_rejected_candidates_recorded"
            ]
        ),
        "resolved_would_win": (
            state["resolved_would_win"]
        ),
        "resolved_would_lose": (
            state["resolved_would_lose"]
        ),
        "pending": state["pending"],
        "counterfactual_win_rate_pct": (
            counterfactual_win_rate
        ),
        "last_scan_at": state.get(
            "last_scan_at"
        ),
    }