from __future__ import annotations

import gc
import hashlib
import json
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

import requests

from python.phase22_counterfactual import (
    DEFAULT_STATE_PATH as COUNTERFACTUAL_STATE_PATH,
    load_state as load_counterfactual_state,
)
from python.storage_paths import data_path


VERSION = "phase22_winrate_intelligence_v1"
MARKET_STATE_PATH = data_path("phase22_market_observations.json")
RESEARCH_STATE_PATH = data_path("phase22_winrate_research.json")
PAPER_HISTORY_PATH = data_path("paper_trade_history.json")

MAX_OBSERVATIONS_PER_TOKEN = max(
    30,
    int(os.getenv("PHASE22_MAX_OBSERVATIONS_PER_TOKEN", "36")),
)
MAX_TRACKED_TOKENS = max(
    100,
    int(os.getenv("PHASE22_MAX_TRACKED_TOKENS", "240")),
)
OBSERVER_MAX_ADDRESSES = max(
    1,
    min(
        300,
        int(os.getenv("PHASE22_OBSERVER_MAX_ADDRESSES", "120")),
    ),
)
COUNTERFACTUAL_HORIZON_MINUTES = max(
    30,
    int(os.getenv("PHASE22_COUNTERFACTUAL_HORIZON_MINUTES", "360")),
)
BATCH_SIZE = 30

MODEL_FEATURES = (
    "score",
    "liquidity_usd",
    "volume_24h_usd",
    "buy_sell_ratio",
    "transactions_24h",
    "token_age_minutes",
    "price_change_m5_pct",
    "price_change_h1_pct",
    "volume_velocity_ratio_m5_vs_h1",
    "buy_pressure_m5",
    "liquidity_to_fdv",
    "volume_to_liquidity",
)


def contract() -> dict[str, Any]:
    return {
        "version": VERSION,
        "simulation_only": True,
        "research_only": True,
        "production_champion_mutation_allowed": False,
        "automatic_production_promotion_allowed": False,
        "live_execution_allowed": False,
        "probability_model_controls_entries": False,
        "shadow_recommendations_only": True,
        "counterfactual_horizon_minutes": (
            COUNTERFACTUAL_HORIZON_MINUTES
        ),
    }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_time(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        text = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _number(value: Any) -> float | None:
    try:
        if value is None:
            return None
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _positive(value: Any) -> float | None:
    result = _number(value)
    if result is None or result <= 0:
        return None
    return result


def _integer(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _atomic_write(path: str | Path, payload: dict[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        prefix=path.name + ".",
        suffix=".tmp",
        dir=str(path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, separators=(",", ":"), sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        try:
            if os.path.exists(temporary):
                os.unlink(temporary)
        except OSError:
            pass


def _load_json(path: str | Path, default: Any) -> Any:
    path = Path(path)
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return default


def _prune_market_state_in_place(state: dict[str, Any]) -> None:
    """Bound persisted Phase 22 market evidence before any rewrite.

    This is intentionally applied immediately after loading so stale history
    cannot remain resident while the scanner builds the next snapshot batch.
    """
    token_map = state.get("tokens")
    if not isinstance(token_map, dict):
        state["tokens"] = {}
        return

    for address in list(token_map):
        bucket = token_map.get(address)
        if not isinstance(bucket, list):
            del token_map[address]
            continue
        if len(bucket) > MAX_OBSERVATIONS_PER_TOKEN:
            token_map[address] = bucket[-MAX_OBSERVATIONS_PER_TOKEN:]

    if len(token_map) > MAX_TRACKED_TOKENS:
        ordered = sorted(
            token_map.items(),
            key=lambda item: (
                item[1][-1].get("observed_at", "")
                if item[1]
                else ""
            ),
            reverse=True,
        )
        state["tokens"] = dict(ordered[:MAX_TRACKED_TOKENS])

    # Release discarded buckets before the write/next scanner stage. This
    # matters on the 1 GB production container where the old state could
    # otherwise overlap with JSON serialization and trigger an OOM kill.
    gc.collect()


def _default_market_state() -> dict[str, Any]:
    return {
        "version": VERSION,
        "simulation_only": True,
        "tokens": {},
        "last_updated_at": None,
    }


def load_market_state(
    path: str | Path = MARKET_STATE_PATH,
) -> dict[str, Any]:
    payload = _load_json(path, _default_market_state())
    if not isinstance(payload, dict):
        return _default_market_state()
    payload.setdefault("version", VERSION)
    payload.setdefault("simulation_only", True)
    if not isinstance(payload.get("tokens"), dict):
        payload["tokens"] = {}
    _prune_market_state_in_place(payload)
    return payload


def _window_value(mapping: Any, key: str) -> float | None:
    if not isinstance(mapping, dict):
        return None
    return _number(mapping.get(key))


def _tx_window(mapping: Any, key: str) -> tuple[int, int]:
    if not isinstance(mapping, dict):
        return 0, 0
    item = mapping.get(key)
    if not isinstance(item, dict):
        return 0, 0
    return _integer(item.get("buys")), _integer(item.get("sells"))


def normalize_scanner_token(
    token: dict[str, Any],
    observed_at: str | None = None,
) -> dict[str, Any] | None:
    address = str(token.get("address") or "").strip()
    price = _positive(token.get("price"))
    if not address or price is None:
        return None

    volume_windows = token.get("volume_windows")
    if not isinstance(volume_windows, dict):
        volume_windows = {}

    transaction_windows = token.get("transaction_windows")
    if not isinstance(transaction_windows, dict):
        transaction_windows = {}

    price_change = token.get("price_change")
    if not isinstance(price_change, dict):
        price_change = {}

    buys_h24 = _integer(token.get("buys"))
    sells_h24 = _integer(token.get("sells"))
    if not buys_h24 and not sells_h24:
        buys_h24, sells_h24 = _tx_window(
            transaction_windows,
            "h24",
        )

    return {
        "observed_at": observed_at or _now(),
        "address": address,
        "name": token.get("name"),
        "symbol": token.get("symbol"),
        "price": price,
        "score": _integer(token.get("score")),
        "liquidity_usd": _number(
            token.get("liquidity")
        ),
        "volume_24h_usd": (
            _number(token.get("volume_24h"))
            if token.get("volume_24h") is not None
            else _window_value(volume_windows, "h24")
        ),
        "buys_24h": buys_h24,
        "sells_24h": sells_h24,
        "transactions_24h": (
            _integer(token.get("transactions"))
            or buys_h24 + sells_h24
        ),
        "volume_m5_usd": _window_value(volume_windows, "m5"),
        "volume_h1_usd": _window_value(volume_windows, "h1"),
        "volume_h6_usd": _window_value(volume_windows, "h6"),
        "price_change_m5_pct": _window_value(price_change, "m5"),
        "price_change_h1_pct": _window_value(price_change, "h1"),
        "price_change_h6_pct": _window_value(price_change, "h6"),
        "price_change_h24_pct": _window_value(price_change, "h24"),
        "txns_m5": {
            "buys": _tx_window(transaction_windows, "m5")[0],
            "sells": _tx_window(transaction_windows, "m5")[1],
        },
        "txns_h1": {
            "buys": _tx_window(transaction_windows, "h1")[0],
            "sells": _tx_window(transaction_windows, "h1")[1],
        },
        "pair_created_at_ms": _integer(
            token.get("pair_created_at")
        ) or None,
        "fdv": _number(token.get("fdv")),
        "market_cap": _number(token.get("market_cap")),
        "boosts_active": _integer(
            token.get("boosts_active")
        ),
        "website_count": _integer(
            token.get("website_count")
        ),
        "social_count": _integer(
            token.get("social_count")
        ),
        "source": "scanner",
    }


def record_market_snapshots(
    tokens: Iterable[dict[str, Any]],
    *,
    path: str | Path = MARKET_STATE_PATH,
    observed_at: str | None = None,
) -> dict[str, Any]:
    observed_at = observed_at or _now()
    state = load_market_state(path)
    token_map = state["tokens"]
    added = 0

    for token in tokens:
        if not isinstance(token, dict):
            continue
        snapshot = normalize_scanner_token(
            token,
            observed_at=observed_at,
        )
        if snapshot is None:
            continue

        address = snapshot["address"]
        bucket = token_map.setdefault(address, [])
        if not isinstance(bucket, list):
            bucket = []
            token_map[address] = bucket

        if (
            bucket
            and bucket[-1].get("observed_at")
            == snapshot["observed_at"]
        ):
            bucket[-1] = snapshot
        else:
            bucket.append(snapshot)
            added += 1

        if len(bucket) > MAX_OBSERVATIONS_PER_TOKEN:
            del bucket[:-MAX_OBSERVATIONS_PER_TOKEN]

    if len(token_map) > MAX_TRACKED_TOKENS:
        ordered = sorted(
            token_map.items(),
            key=lambda item: (
                item[1][-1].get("observed_at", "")
                if item[1]
                else ""
            ),
            reverse=True,
        )
        state["tokens"] = dict(
            ordered[:MAX_TRACKED_TOKENS]
        )

    state["last_updated_at"] = observed_at
    _atomic_write(path, state)

    return {
        "added": added,
        "tracked_tokens": len(state["tokens"]),
        "last_updated_at": observed_at,
    }


def _best_pair_for_address(
    address: str,
    pairs: Iterable[dict[str, Any]],
) -> dict[str, Any] | None:
    candidates = []
    for pair in pairs:
        if not isinstance(pair, dict):
            continue
        if pair.get("chainId") != "solana":
            continue
        base = pair.get("baseToken") or {}
        if str(base.get("address") or "") != address:
            continue
        price = _positive(pair.get("priceUsd"))
        if price is None:
            continue
        liquidity = _number(
            (pair.get("liquidity") or {}).get("usd")
        ) or 0.0
        candidates.append((liquidity, pair))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def pair_to_snapshot(
    address: str,
    pair: dict[str, Any],
    *,
    observed_at: str | None = None,
) -> dict[str, Any] | None:
    base = pair.get("baseToken") or {}
    token = {
        "address": address,
        "name": base.get("name"),
        "symbol": base.get("symbol"),
        "price": pair.get("priceUsd"),
        "score": 0,
        "liquidity": (
            pair.get("liquidity") or {}
        ).get("usd"),
        "volume_24h": (
            pair.get("volume") or {}
        ).get("h24"),
        "volume_windows": pair.get("volume") or {},
        "transaction_windows": pair.get("txns") or {},
        "price_change": pair.get("priceChange") or {},
        "pair_created_at": pair.get("pairCreatedAt"),
        "fdv": pair.get("fdv"),
        "market_cap": pair.get("marketCap"),
        "boosts_active": (
            pair.get("boosts") or {}
        ).get("active", 0),
        "website_count": len(
            (pair.get("info") or {}).get("websites")
            or []
        ),
        "social_count": len(
            (pair.get("info") or {}).get("socials")
            or []
        ),
    }
    h24 = (pair.get("txns") or {}).get("h24") or {}
    token["buys"] = h24.get("buys", 0)
    token["sells"] = h24.get("sells", 0)
    token["transactions"] = (
        _integer(token["buys"])
        + _integer(token["sells"])
    )
    snapshot = normalize_scanner_token(
        token,
        observed_at=observed_at,
    )
    if snapshot is not None:
        snapshot["source"] = "dexscreener_observer"
    return snapshot


def fetch_market_snapshots(
    addresses: Iterable[str],
    *,
    request_get: Callable[..., Any] = requests.get,
    timeout: float = 10.0,
    observed_at: str | None = None,
) -> dict[str, dict[str, Any]]:
    unique = []
    seen = set()
    for raw in addresses:
        address = str(raw or "").strip()
        if not address or address in seen:
            continue
        seen.add(address)
        unique.append(address)

    observed_at = observed_at or _now()
    result: dict[str, dict[str, Any]] = {}

    for start in range(0, len(unique), BATCH_SIZE):
        batch = unique[start : start + BATCH_SIZE]
        url = (
            "https://api.dexscreener.com/"
            "tokens/v1/solana/"
            + ",".join(batch)
        )
        response = request_get(url, timeout=timeout)
        if getattr(response, "status_code", 0) != 200:
            continue
        try:
            pairs = response.json()
        except Exception:
            continue
        if not isinstance(pairs, list):
            continue

        for address in batch:
            pair = _best_pair_for_address(
                address,
                pairs,
            )
            if pair is None:
                continue
            snapshot = pair_to_snapshot(
                address,
                pair,
                observed_at=observed_at,
            )
            if snapshot is not None:
                result[address] = snapshot

    return result


def _record_observer_snapshots(
    snapshots: dict[str, dict[str, Any]],
    *,
    path: str | Path = MARKET_STATE_PATH,
) -> None:
    state = load_market_state(path)
    tokens = state["tokens"]

    for address, snapshot in snapshots.items():
        bucket = tokens.setdefault(address, [])
        if not isinstance(bucket, list):
            bucket = []
            tokens[address] = bucket
        bucket.append(snapshot)
        if len(bucket) > MAX_OBSERVATIONS_PER_TOKEN:
            del bucket[:-MAX_OBSERVATIONS_PER_TOKEN]

    state["last_updated_at"] = _now()
    _atomic_write(path, state)


def _counterfactual_pending_records(
    state: dict[str, Any],
) -> list[dict[str, Any]]:
    records = state.get("records")
    if not isinstance(records, list):
        return []
    return [
        item
        for item in records
        if isinstance(item, dict)
        and item.get("outcome") == "pending"
        and item.get("address")
    ]


def _age_minutes(
    start: Any,
    end: Any,
) -> float | None:
    a = _parse_time(start)
    b = _parse_time(end)
    if a is None or b is None:
        return None
    return max(0.0, (b - a).total_seconds() / 60.0)


def _recalculate_counterfactual_summary(
    state: dict[str, Any],
) -> None:
    records = state.get("records")
    if not isinstance(records, list):
        records = []
        state["records"] = records

    state["total_rejected_candidates_recorded"] = len(records)
    state["resolved_would_win"] = sum(
        r.get("outcome") == "would_win"
        for r in records
        if isinstance(r, dict)
    )
    state["resolved_would_lose"] = sum(
        r.get("outcome") == "would_lose"
        for r in records
        if isinstance(r, dict)
    )
    state["pending"] = sum(
        r.get("outcome") == "pending"
        for r in records
        if isinstance(r, dict)
    )
    state["censored"] = sum(
        r.get("outcome") == "censored"
        for r in records
        if isinstance(r, dict)
    )


def apply_counterfactual_observations(
    snapshots: dict[str, dict[str, Any]],
    *,
    counterfactual_path: str | Path = COUNTERFACTUAL_STATE_PATH,
    observed_at: str | None = None,
    horizon_minutes: int = COUNTERFACTUAL_HORIZON_MINUTES,
) -> dict[str, Any]:
    observed_at = observed_at or _now()
    state = load_counterfactual_state(counterfactual_path)
    resolved = 0
    censored = 0
    observed = 0

    for record in _counterfactual_pending_records(state):
        age = _age_minutes(
            record.get("observed_at"),
            observed_at,
        )
        if (
            age is not None
            and age >= float(horizon_minutes)
        ):
            record["outcome"] = "censored"
            record["resolved_at"] = observed_at
            record["resolution_reason"] = (
                "observation_horizon_expired"
            )
            censored += 1
            continue

        address = str(record.get("address"))
        snapshot = snapshots.get(address)
        if not isinstance(snapshot, dict):
            continue

        price = _positive(snapshot.get("price"))
        if price is None:
            continue

        observed += 1
        record["future_observations"] = (
            _integer(record.get("future_observations"))
            + 1
        )
        record["last_observed_at"] = observed_at

        old_min = _positive(
            record.get("minimum_observed_price")
        )
        old_max = _positive(
            record.get("maximum_observed_price")
        )
        record["minimum_observed_price"] = (
            price if old_min is None else min(old_min, price)
        )
        record["maximum_observed_price"] = (
            price if old_max is None else max(old_max, price)
        )

        path = record.setdefault(
            "price_path",
            [],
        )
        if isinstance(path, list):
            path.append(
                {
                    "observed_at": observed_at,
                    "price": price,
                }
            )
            if len(path) > MAX_OBSERVATIONS_PER_TOKEN:
                del path[:-MAX_OBSERVATIONS_PER_TOKEN]

        target = _positive(
            record.get(
                "counterfactual_take_profit_price"
            )
        )
        stop = _positive(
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

    _recalculate_counterfactual_summary(state)
    _atomic_write(counterfactual_path, state)

    return {
        "observed": observed,
        "resolved": resolved,
        "censored": censored,
        "pending": state.get("pending", 0),
    }


def observe_pending_counterfactuals(
    *,
    counterfactual_path: str | Path = COUNTERFACTUAL_STATE_PATH,
    market_path: str | Path = MARKET_STATE_PATH,
    fetcher: Callable[..., dict[str, dict[str, Any]]] = (
        fetch_market_snapshots
    ),
    max_addresses: int = OBSERVER_MAX_ADDRESSES,
    observed_at: str | None = None,
) -> dict[str, Any]:
    observed_at = observed_at or _now()
    state = load_counterfactual_state(counterfactual_path)
    pending = _counterfactual_pending_records(state)

    pending.sort(
        key=lambda item: str(
            item.get("last_observed_at")
            or item.get("observed_at")
            or ""
        )
    )

    addresses = []
    seen = set()
    for record in pending:
        address = str(record.get("address") or "")
        if not address or address in seen:
            continue
        seen.add(address)
        addresses.append(address)
        if len(addresses) >= max_addresses:
            break

    snapshots = (
        fetcher(
            addresses,
            observed_at=observed_at,
        )
        if addresses
        else {}
    )

    if snapshots:
        _record_observer_snapshots(
            snapshots,
            path=market_path,
        )

    result = apply_counterfactual_observations(
        snapshots,
        counterfactual_path=counterfactual_path,
        observed_at=observed_at,
    )
    result["requested_addresses"] = len(addresses)
    result["received_snapshots"] = len(snapshots)
    return result


def _safe_ratio(
    numerator: Any,
    denominator: Any,
) -> float | None:
    a = _number(numerator)
    b = _number(denominator)
    if a is None or b is None or b == 0:
        return None
    return a / b


def temporal_features(
    snapshot: dict[str, Any],
) -> dict[str, float | None]:
    buys = _integer(snapshot.get("buys_24h"))
    sells = _integer(snapshot.get("sells_24h"))
    m5 = snapshot.get("txns_m5") or {}
    h1 = snapshot.get("txns_h1") or {}
    m5_buys = _integer(m5.get("buys"))
    m5_sells = _integer(m5.get("sells"))
    h1_buys = _integer(h1.get("buys"))
    h1_sells = _integer(h1.get("sells"))

    volume_m5 = _number(snapshot.get("volume_m5_usd"))
    volume_h1 = _number(snapshot.get("volume_h1_usd"))

    volume_velocity_ratio = None
    if (
        volume_m5 is not None
        and volume_h1 is not None
        and volume_h1 > 0
    ):
        volume_velocity_ratio = (
            (volume_m5 / 5.0)
            / (volume_h1 / 60.0)
        )

    observed = _parse_time(snapshot.get("observed_at"))
    created_ms = _number(
        snapshot.get("pair_created_at_ms")
    )
    token_age = None
    if observed is not None and created_ms is not None:
        created = datetime.fromtimestamp(
            created_ms / 1000.0,
            tz=timezone.utc,
        )
        token_age = max(
            0.0,
            (observed - created).total_seconds()
            / 60.0,
        )

    liquidity = _number(snapshot.get("liquidity_usd"))
    fdv = _number(snapshot.get("fdv"))
    volume_24h = _number(
        snapshot.get("volume_24h_usd")
    )

    return {
        "buy_sell_ratio": (
            buys / sells
            if sells > 0
            else None
        ),
        "buy_pressure_24h": (
            buys / (buys + sells)
            if buys + sells > 0
            else None
        ),
        "buy_pressure_m5": (
            m5_buys / (m5_buys + m5_sells)
            if m5_buys + m5_sells > 0
            else None
        ),
        "buy_pressure_h1": (
            h1_buys / (h1_buys + h1_sells)
            if h1_buys + h1_sells > 0
            else None
        ),
        "volume_velocity_ratio_m5_vs_h1": (
            volume_velocity_ratio
        ),
        "token_age_minutes": token_age,
        "liquidity_to_fdv": _safe_ratio(
            liquidity,
            fdv,
        ),
        "volume_to_liquidity": _safe_ratio(
            volume_24h,
            liquidity,
        ),
        "price_change_m5_pct": _number(
            snapshot.get("price_change_m5_pct")
        ),
        "price_change_h1_pct": _number(
            snapshot.get("price_change_h1_pct")
        ),
        "price_change_h6_pct": _number(
            snapshot.get("price_change_h6_pct")
        ),
        "boosts_active": _number(
            snapshot.get("boosts_active")
        ),
        "social_presence_count": float(
            _integer(snapshot.get("website_count"))
            + _integer(snapshot.get("social_count"))
        ),
    }


def _repeated_snapshot_features_from_history(
    history: list[dict[str, Any]],
) -> dict[str, float | None]:
    if not history:
        return {}

    latest = history[-1]
    features = temporal_features(latest)

    if len(history) >= 2:
        previous = history[-2]
        p0 = _positive(previous.get("price"))
        p1 = _positive(latest.get("price"))
        l0 = _number(previous.get("liquidity_usd"))
        l1 = _number(latest.get("liquidity_usd"))
        v0 = _number(previous.get("volume_24h_usd"))
        v1 = _number(latest.get("volume_24h_usd"))

        features["price_change_since_last_pct"] = (
            ((p1 / p0) - 1.0) * 100.0
            if p0 and p1
            else None
        )
        features["liquidity_change_since_last_pct"] = (
            ((l1 / l0) - 1.0) * 100.0
            if l0 not in (None, 0)
            and l1 is not None
            else None
        )
        features["volume_change_since_last_pct"] = (
            ((v1 / v0) - 1.0) * 100.0
            if v0 not in (None, 0)
            and v1 is not None
            else None
        )
    else:
        features["price_change_since_last_pct"] = None
        features["liquidity_change_since_last_pct"] = None
        features["volume_change_since_last_pct"] = None

    return features


def repeated_snapshot_features(
    address: str,
    *,
    path: str | Path = MARKET_STATE_PATH,
) -> dict[str, float | None]:
    state = load_market_state(path)
    history = state["tokens"].get(address) or []
    if not isinstance(history, list):
        return {}
    return _repeated_snapshot_features_from_history(history)


def attach_features_to_tokens(
    tokens: Iterable[dict[str, Any]],
    *,
    market_path: str | Path = MARKET_STATE_PATH,
) -> int:
    state = load_market_state(market_path)
    attached = 0

    for token in tokens:
        if not isinstance(token, dict):
            continue
        address = str(token.get("address") or "")
        history = state["tokens"].get(address) or []
        if not history:
            continue
        # Reuse the market state loaded once above.  The old
        # implementation called repeated_snapshot_features() here,
        # which re-read and parsed the entire market JSON once per
        # token.  Production market state can be tens of MB, turning
        # a small token batch into hundreds of MB of redundant JSON
        # parsing every scan.
        features = _repeated_snapshot_features_from_history(
            history
        )
        token["phase22_features"] = features
        attached += 1

    return attached


def enrich_counterfactual_entries(
    *,
    counterfactual_path: str | Path = COUNTERFACTUAL_STATE_PATH,
    market_path: str | Path = MARKET_STATE_PATH,
) -> int:
    cf = load_counterfactual_state(counterfactual_path)
    market = load_market_state(market_path)
    changed = 0

    for record in cf.get("records", []):
        if not isinstance(record, dict):
            continue
        if isinstance(record.get("phase22_features"), dict):
            continue
        address = str(record.get("address") or "")
        history = market["tokens"].get(address) or []
        if not history:
            continue

        entry_time = _parse_time(record.get("observed_at"))
        eligible = []
        for snapshot in history:
            snap_time = _parse_time(
                snapshot.get("observed_at")
            )
            if (
                snap_time is not None
                and (
                    entry_time is None
                    or snap_time <= entry_time
                )
            ):
                eligible.append(snapshot)

        snapshot = (
            eligible[-1]
            if eligible
            else history[0]
        )
        features = temporal_features(snapshot)
        features["score"] = _number(record.get("score"))
        features["liquidity_usd"] = _number(
            record.get("liquidity_usd")
        )
        features["volume_24h_usd"] = _number(
            record.get("volume_24h_usd")
        )
        features["transactions_24h"] = _number(
            record.get("transactions_24h")
        )
        record["phase22_features"] = features
        changed += 1

    if changed:
        _atomic_write(counterfactual_path, cf)
    return changed


def counterfactual_rows(
    *,
    counterfactual_path: str | Path = COUNTERFACTUAL_STATE_PATH,
) -> list[dict[str, Any]]:
    state = load_counterfactual_state(counterfactual_path)
    rows = []
    for record in state.get("records", []):
        if not isinstance(record, dict):
            continue
        outcome = record.get("outcome")
        if outcome not in {"would_win", "would_lose"}:
            continue
        features = dict(
            record.get("phase22_features")
            if isinstance(
                record.get("phase22_features"),
                dict,
            )
            else {}
        )
        features.setdefault(
            "score",
            _number(record.get("score")),
        )
        features.setdefault(
            "liquidity_usd",
            _number(record.get("liquidity_usd")),
        )
        features.setdefault(
            "volume_24h_usd",
            _number(record.get("volume_24h_usd")),
        )
        features.setdefault(
            "transactions_24h",
            _number(record.get("transactions_24h")),
        )
        rows.append(
            {
                "timestamp": record.get("observed_at"),
                "address": record.get("address"),
                "decision": "rejected",
                "win": outcome == "would_win",
                "outcome": outcome,
                "features": features,
                "rejection_reasons": list(
                    record.get("rejection_reasons")
                    or []
                ),
            }
        )
    return rows


def _load_closed_trades(
    path: str | Path = PAPER_HISTORY_PATH,
) -> list[dict[str, Any]]:
    payload = _load_json(path, {})
    if not isinstance(payload, dict):
        return []
    rows = payload.get("closed_trades")
    return rows if isinstance(rows, list) else []


def paper_trade_rows(
    closed_trades: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    rows = []
    for trade in closed_trades:
        if not isinstance(trade, dict):
            continue
        pnl = _number(trade.get("realized_pnl_usd"))
        if pnl is None:
            continue

        phase22 = trade.get("phase22_features_at_entry")
        if not isinstance(phase22, dict):
            phase22 = {}

        buys = _number(trade.get("buys_at_entry"))
        sells = _number(trade.get("sells_at_entry"))
        ratio = _number(
            trade.get("buy_sell_ratio_at_entry")
        )
        if (
            ratio is None
            and buys is not None
            and sells not in (None, 0)
        ):
            ratio = buys / sells

        features = dict(phase22)
        features.setdefault(
            "score",
            _number(
                trade.get(
                    "score_at_entry",
                    trade.get("score"),
                )
            ),
        )
        features.setdefault(
            "liquidity_usd",
            _number(trade.get("liquidity_at_entry")),
        )
        features.setdefault(
            "volume_24h_usd",
            _number(
                trade.get(
                    "volume_24h_at_entry",
                    trade.get("volume_at_entry"),
                )
            ),
        )
        features.setdefault(
            "buy_sell_ratio",
            ratio,
        )
        features.setdefault(
            "transactions_24h",
            _number(
                trade.get("transactions_at_entry")
            ),
        )
        features.setdefault(
            "token_age_minutes",
            _number(trade.get("token_age_at_entry")),
        )

        rows.append(
            {
                "timestamp": (
                    trade.get("opened_at")
                    or trade.get("closed_at")
                ),
                "address": trade.get("address"),
                "decision": "taken",
                "win": pnl > 0,
                "outcome": (
                    "win"
                    if pnl > 0
                    else "loss"
                    if pnl < 0
                    else "breakeven"
                ),
                "pnl_usd": pnl,
                "features": features,
            }
        )
    return rows


def build_research_dataset(
    *,
    closed_trades: Iterable[dict[str, Any]] | None = None,
    counterfactual_path: str | Path = COUNTERFACTUAL_STATE_PATH,
) -> list[dict[str, Any]]:
    if closed_trades is None:
        closed_trades = _load_closed_trades()
    rows = paper_trade_rows(closed_trades)
    rows.extend(
        counterfactual_rows(
            counterfactual_path=counterfactual_path
        )
    )
    rows.sort(
        key=lambda row: (
            _parse_time(row.get("timestamp"))
            or datetime.min.replace(tzinfo=timezone.utc)
        )
    )
    return rows


def assert_no_temporal_leakage(
    rows: list[dict[str, Any]],
) -> None:
    previous = None
    for row in rows:
        current = _parse_time(row.get("timestamp"))
        if current is None:
            continue
        if previous is not None and current < previous:
            raise ValueError(
                "Research rows are not chronological"
            )
        previous = current

        features = row.get("features")
        if not isinstance(features, dict):
            raise ValueError("Missing feature dictionary")
        forbidden = {
            "exit_price",
            "realized_pnl_usd",
            "realized_pnl_pct",
            "resolution_price",
            "closed_at",
        }
        if forbidden.intersection(features):
            raise ValueError(
                "Outcome leakage found in entry features"
            )


def chronological_split(
    rows: list[dict[str, Any]],
    *,
    development_pct: float = 0.60,
    validation_pct: float = 0.20,
) -> dict[str, list[dict[str, Any]]]:
    assert_no_temporal_leakage(rows)
    n = len(rows)
    dev_end = int(n * development_pct)
    val_end = dev_end + int(n * validation_pct)
    return {
        "development": rows[:dev_end],
        "validation": rows[dev_end:val_end],
        "sealed_holdout": rows[val_end:],
    }


def wilson_lower_95(
    wins: int,
    total: int,
) -> float:
    if total <= 0:
        return 0.0
    z = 1.959963984540054
    p = wins / total
    denominator = 1.0 + z * z / total
    centre = p + z * z / (2.0 * total)
    margin = z * math.sqrt(
        (p * (1.0 - p) + z * z / (4.0 * total))
        / total
    )
    return max(
        0.0,
        (centre - margin) / denominator * 100.0,
    )


def binary_metrics(
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    labeled = [
        row
        for row in rows
        if isinstance(row.get("win"), bool)
    ]
    wins = sum(row["win"] for row in labeled)
    total = len(labeled)
    return {
        "observations": total,
        "wins": wins,
        "losses": total - wins,
        "win_rate_pct": (
            wins / total * 100.0
            if total
            else 0.0
        ),
        "wilson_lower_95_pct": (
            wilson_lower_95(wins, total)
        ),
    }


def decision_matrix(
    rows: list[dict[str, Any]],
) -> dict[str, int]:
    matrix = {
        "taken_winner": 0,
        "taken_loser": 0,
        "rejected_would_win": 0,
        "rejected_would_lose": 0,
    }
    for row in rows:
        decision = row.get("decision")
        win = row.get("win")
        if decision == "taken" and win is True:
            matrix["taken_winner"] += 1
        elif decision == "taken" and win is False:
            matrix["taken_loser"] += 1
        elif decision == "rejected" and win is True:
            matrix["rejected_would_win"] += 1
        elif decision == "rejected" and win is False:
            matrix["rejected_would_lose"] += 1
    return matrix


def rejection_reason_analysis(
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if row.get("decision") != "rejected":
            continue
        for reason in row.get("rejection_reasons") or []:
            grouped.setdefault(str(reason), []).append(row)

    result = []
    for reason, items in grouped.items():
        metrics = binary_metrics(items)
        result.append(
            {
                "reason": reason,
                **metrics,
            }
        )
    result.sort(
        key=lambda item: (
            -item["observations"],
            -item["win_rate_pct"],
            item["reason"],
        )
    )
    return result


def feature_fingerprints(
    rows: list[dict[str, Any]],
    feature_names: Iterable[str] = MODEL_FEATURES,
) -> list[dict[str, Any]]:
    result = []
    for name in feature_names:
        winner_values = []
        loser_values = []
        for row in rows:
            value = _number(
                (row.get("features") or {}).get(name)
            )
            if value is None:
                continue
            if row.get("win") is True:
                winner_values.append(value)
            elif row.get("win") is False:
                loser_values.append(value)

        if not winner_values or not loser_values:
            continue

        winner_values.sort()
        loser_values.sort()

        def median(values: list[float]) -> float:
            n = len(values)
            middle = n // 2
            if n % 2:
                return values[middle]
            return (
                values[middle - 1]
                + values[middle]
            ) / 2.0

        win_median = median(winner_values)
        loss_median = median(loser_values)
        result.append(
            {
                "feature": name,
                "winner_count": len(winner_values),
                "loser_count": len(loser_values),
                "winner_median": win_median,
                "loser_median": loss_median,
                "median_gap": (
                    win_median - loss_median
                ),
            }
        )

    result.sort(
        key=lambda item: abs(item["median_gap"]),
        reverse=True,
    )
    return result


def generate_feature_candidates(
    development: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    candidates = []
    for fingerprint in feature_fingerprints(development):
        name = fingerprint["feature"]
        winner_median = fingerprint["winner_median"]
        loser_median = fingerprint["loser_median"]
        threshold = (
            winner_median + loser_median
        ) / 2.0
        direction = (
            "gte"
            if winner_median >= loser_median
            else "lte"
        )
        candidates.append(
            {
                "feature": name,
                "direction": direction,
                "threshold": threshold,
            }
        )
    return candidates


def apply_candidate(
    rows: list[dict[str, Any]],
    candidate: dict[str, Any],
) -> list[dict[str, Any]]:
    name = str(candidate["feature"])
    threshold = float(candidate["threshold"])
    direction = candidate["direction"]
    selected = []

    for row in rows:
        value = _number(
            (row.get("features") or {}).get(name)
        )
        if value is None:
            continue
        if (
            direction == "gte"
            and value >= threshold
        ) or (
            direction == "lte"
            and value <= threshold
        ):
            selected.append(row)
    return selected


def rank_candidates(
    development: list[dict[str, Any]],
    validation: list[dict[str, Any]],
    *,
    minimum_validation: int = 25,
    maximum_gap_pct: float = 15.0,
) -> list[dict[str, Any]]:
    board = []
    for candidate in generate_feature_candidates(
        development
    ):
        dev_rows = apply_candidate(
            development,
            candidate,
        )
        val_rows = apply_candidate(
            validation,
            candidate,
        )
        dev = binary_metrics(dev_rows)
        val = binary_metrics(val_rows)
        gap = abs(
            dev["win_rate_pct"]
            - val["win_rate_pct"]
        )
        eligible = (
            val["observations"] >= minimum_validation
            and gap <= maximum_gap_pct
        )
        board.append(
            {
                **candidate,
                "development": dev,
                "validation": val,
                "dev_validation_gap_pct": gap,
                "eligible": eligible,
            }
        )

    board.sort(
        key=lambda item: (
            not item["eligible"],
            -item["validation"][
                "wilson_lower_95_pct"
            ],
            -item["validation"]["win_rate_pct"],
            -item["validation"]["observations"],
        )
    )
    return board


def _feature_vector(
    row: dict[str, Any],
    feature_names: Iterable[str],
) -> list[float] | None:
    features = row.get("features") or {}
    values = []
    for name in feature_names:
        value = _number(features.get(name))
        if value is None:
            return None
        values.append(value)
    return values


def fit_probability_model(
    rows: list[dict[str, Any]],
    *,
    feature_names: tuple[str, ...] = (
        "score",
        "liquidity_usd",
        "volume_24h_usd",
        "buy_sell_ratio",
        "transactions_24h",
    ),
    iterations: int = 250,
    learning_rate: float = 0.05,
    l2: float = 0.01,
) -> dict[str, Any] | None:
    samples = []
    for row in rows:
        vector = _feature_vector(
            row,
            feature_names,
        )
        if vector is None:
            continue
        if not isinstance(row.get("win"), bool):
            continue
        samples.append(
            (vector, 1.0 if row["win"] else 0.0)
        )

    if len(samples) < 30:
        return None

    dimensions = len(feature_names)
    means = [
        sum(x[j] for x, _ in samples)
        / len(samples)
        for j in range(dimensions)
    ]
    scales = []
    for j in range(dimensions):
        variance = sum(
            (x[j] - means[j]) ** 2
            for x, _ in samples
        ) / len(samples)
        scale = math.sqrt(variance)
        scales.append(scale if scale > 1e-12 else 1.0)

    normalized = [
        (
            [
                (x[j] - means[j]) / scales[j]
                for j in range(dimensions)
            ],
            y,
        )
        for x, y in samples
    ]

    weights = [0.0] * dimensions
    bias = 0.0

    for _ in range(iterations):
        grad_w = [0.0] * dimensions
        grad_b = 0.0

        for x, y in normalized:
            z = bias + sum(
                w * value
                for w, value in zip(weights, x)
            )
            z = max(-35.0, min(35.0, z))
            probability = 1.0 / (1.0 + math.exp(-z))
            error = probability - y
            grad_b += error
            for j in range(dimensions):
                grad_w[j] += error * x[j]

        n = float(len(normalized))
        bias -= learning_rate * grad_b / n
        for j in range(dimensions):
            gradient = (
                grad_w[j] / n
                + l2 * weights[j]
            )
            weights[j] -= learning_rate * gradient

    return {
        "version": "phase22_logistic_probability_v1",
        "research_only": True,
        "feature_names": list(feature_names),
        "means": means,
        "scales": scales,
        "weights": weights,
        "bias": bias,
        "training_observations": len(samples),
    }


def predict_probability(
    model: dict[str, Any],
    row: dict[str, Any],
) -> float | None:
    names = tuple(model.get("feature_names") or [])
    vector = _feature_vector(row, names)
    if vector is None:
        return None

    means = model.get("means") or []
    scales = model.get("scales") or []
    weights = model.get("weights") or []
    if not (
        len(vector)
        == len(means)
        == len(scales)
        == len(weights)
    ):
        return None

    z = _number(model.get("bias")) or 0.0
    for value, mean, scale, weight in zip(
        vector,
        means,
        scales,
        weights,
    ):
        scale = float(scale) or 1.0
        z += (
            (value - float(mean))
            / scale
            * float(weight)
        )

    z = max(-35.0, min(35.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def walk_forward_probability_test(
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    split = chronological_split(rows)
    model = fit_probability_model(
        split["development"]
    )
    if model is None:
        return {
            "ready": False,
            "reason": "insufficient_complete_training_rows",
            "validation": {
                "observations": 0,
                "wins": 0,
                "win_rate_pct": 0.0,
                "wilson_lower_95_pct": 0.0,
            },
        }

    scored = []
    for row in split["validation"]:
        probability = predict_probability(
            model,
            row,
        )
        if probability is None:
            continue
        scored.append(
            {
                **row,
                "predicted_win_probability": probability,
            }
        )

    if not scored:
        return {
            "ready": False,
            "reason": "no_complete_validation_rows",
            "validation": binary_metrics([]),
        }

    scored.sort(
        key=lambda item: item[
            "predicted_win_probability"
        ],
        reverse=True,
    )
    top_count = max(1, len(scored) // 2)
    selected = scored[:top_count]
    metrics = binary_metrics(selected)

    return {
        "ready": metrics["observations"] >= 25,
        "model": model,
        "validation": metrics,
        "selected_fraction": (
            len(selected) / len(scored)
        ),
        "sealed_holdout_used": False,
    }


def classify_regime(
    features: dict[str, Any],
) -> str:
    momentum = _number(
        features.get("price_change_m5_pct")
    )
    velocity = _number(
        features.get(
            "volume_velocity_ratio_m5_vs_h1"
        )
    )
    if (
        momentum is not None
        and velocity is not None
        and momentum >= 5.0
        and velocity >= 1.5
    ):
        return "hot_momentum"
    if (
        momentum is not None
        and momentum <= -5.0
    ):
        return "negative_momentum"
    if (
        velocity is not None
        and velocity < 0.6
    ):
        return "cooling"
    return "normal_or_unknown"


def regime_analysis(
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        regime = classify_regime(
            row.get("features") or {}
        )
        grouped.setdefault(regime, []).append(row)

    result = []
    for regime, items in grouped.items():
        result.append(
            {
                "regime": regime,
                **binary_metrics(items),
            }
        )
    result.sort(
        key=lambda item: (
            -item["observations"],
            item["regime"],
        )
    )
    return result


def build_shadow_recommendations(
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    split = chronological_split(rows)
    board = rank_candidates(
        split["development"],
        split["validation"],
    )
    model_test = walk_forward_probability_test(rows)

    return {
        "version": VERSION,
        "research_only": True,
        "production_champion_mutation_allowed": False,
        "automatic_production_promotion_allowed": False,
        "live_execution_allowed": False,
        "candidate_filters": board[:10],
        "probability_model_validation": model_test,
        "sealed_holdout_rows": len(
            split["sealed_holdout"]
        ),
        "sealed_holdout_used_for_ranking": False,
    }


def run_research_cycle(
    *,
    closed_trades: Iterable[dict[str, Any]] | None = None,
    counterfactual_path: str | Path = COUNTERFACTUAL_STATE_PATH,
    research_path: str | Path = RESEARCH_STATE_PATH,
) -> dict[str, Any]:
    enrich_counterfactual_entries(
        counterfactual_path=counterfactual_path
    )
    rows = build_research_dataset(
        closed_trades=closed_trades,
        counterfactual_path=counterfactual_path,
    )
    assert_no_temporal_leakage(rows)

    split = chronological_split(rows)
    payload = {
        **contract(),
        "generated_at": _now(),
        "dataset_rows": len(rows),
        "decision_matrix": decision_matrix(rows),
        "overall": binary_metrics(rows),
        "rejection_reason_analysis": (
            rejection_reason_analysis(rows)
        ),
        "winner_loser_fingerprints": (
            feature_fingerprints(rows)
        ),
        "regime_analysis": regime_analysis(rows),
        "shadow_recommendations": (
            build_shadow_recommendations(rows)
        ),
        "split_sizes": {
            key: len(value)
            for key, value in split.items()
        },
    }

    evidence = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    payload["evidence_sha256"] = hashlib.sha256(
        evidence
    ).hexdigest()

    _atomic_write(research_path, payload)
    return payload



RESEARCH_INTERVAL_SECONDS = max(
    3600,
    int(os.getenv("PHASE22_RESEARCH_INTERVAL_SECONDS", "3600")),
)


def maybe_run_research_cycle(
    *,
    research_path: str | Path = RESEARCH_STATE_PATH,
) -> dict[str, Any]:
    existing = _load_json(research_path, {})
    if isinstance(existing, dict):
        generated = _parse_time(existing.get("generated_at"))
        now = datetime.now(timezone.utc)
        if (
            generated is not None
            and (now - generated).total_seconds()
            < RESEARCH_INTERVAL_SECONDS
        ):
            return {
                "ran": False,
                "reason": "interval_not_due",
                "last_research_at": existing.get("generated_at"),
            }

    payload = run_research_cycle(
        research_path=research_path
    )
    return {
        "ran": True,
        "dataset_rows": payload.get("dataset_rows", 0),
        "evidence_sha256": payload.get("evidence_sha256"),
    }


def status(
    *,
    counterfactual_path: str | Path = COUNTERFACTUAL_STATE_PATH,
    market_path: str | Path = MARKET_STATE_PATH,
    research_path: str | Path = RESEARCH_STATE_PATH,
) -> dict[str, Any]:
    cf = load_counterfactual_state(counterfactual_path)
    market = load_market_state(market_path)
    research = _load_json(research_path, {})
    if not isinstance(research, dict):
        research = {}

    _recalculate_counterfactual_summary(cf)

    resolved = (
        cf.get("resolved_would_win", 0)
        + cf.get("resolved_would_lose", 0)
    )

    return {
        **contract(),
        "counterfactual": {
            "total": cf.get(
                "total_rejected_candidates_recorded",
                0,
            ),
            "pending": cf.get("pending", 0),
            "would_win": cf.get(
                "resolved_would_win",
                0,
            ),
            "would_lose": cf.get(
                "resolved_would_lose",
                0,
            ),
            "censored": cf.get("censored", 0),
            "resolved_win_rate_pct": (
                cf.get("resolved_would_win", 0)
                / resolved
                * 100.0
                if resolved
                else None
            ),
        },
        "market_observation_tokens": len(
            market.get("tokens", {})
        ),
        "research_dataset_rows": research.get(
            "dataset_rows",
            0,
        ),
        "decision_matrix": research.get(
            "decision_matrix",
            {},
        ),
        "last_research_at": research.get(
            "generated_at"
        ),
        "evidence_sha256": research.get(
            "evidence_sha256"
        ),
    }
