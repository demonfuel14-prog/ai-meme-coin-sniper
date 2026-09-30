from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
import math
from types import MappingProxyType
from typing import Mapping, Sequence

from python.advanced_backtest_contract import (
    ADVANCED_BACKTEST_REQUIRED_FIELDS,
)

CHRONOLOGICAL_REPLAY_VERSION = "chronological_replay_v1"


class ChronologicalReplayError(ValueError):
    pass


@dataclass(frozen=True)
class BacktestObservation:
    index: int
    timestamp: str
    row: Mapping


def _timestamp(value: object) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ChronologicalReplayError("timestamp must be UTC Z format")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise ChronologicalReplayError("invalid timestamp") from exc
    if parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise ChronologicalReplayError("timestamp must be UTC")
    return parsed


def _validate_row(row: Mapping) -> None:
    missing = [
        field
        for field in ADVANCED_BACKTEST_REQUIRED_FIELDS
        if field not in row or row[field] is None
    ]
    if missing:
        raise ChronologicalReplayError(
            "missing required fields: " + ", ".join(missing)
        )

    for field in ("timestamp", "address", "name", "symbol"):
        if not isinstance(row[field], str) or not row[field]:
            raise ChronologicalReplayError(f"{field} must be a non-empty string")

    _timestamp(row["timestamp"])

    for field in ("price", "liquidity_usd", "volume_24h_usd"):
        value = row[field]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ChronologicalReplayError(f"{field} must be numeric")
        if not math.isfinite(float(value)):
            raise ChronologicalReplayError(f"{field} must be finite")
        if field == "price" and value <= 0:
            raise ChronologicalReplayError("price must be greater than zero")
        if field != "price" and value < 0:
            raise ChronologicalReplayError(f"{field} cannot be negative")

    for field in ("buys_24h", "sells_24h"):
        value = row[field]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ChronologicalReplayError(f"{field} must be a nonnegative integer")


class ChronologicalReplay:
    def __init__(self, rows: Sequence[Mapping]):
        if not rows:
            raise ChronologicalReplayError("replay requires observations")

        copied = [deepcopy(dict(row)) for row in rows]
        previous = None
        address = copied[0].get("address")

        for row in copied:
            _validate_row(row)

            if row["address"] != address:
                raise ChronologicalReplayError(
                    "single-dataset replay cannot mix token addresses"
                )

            current = _timestamp(row["timestamp"])

            if previous is not None and current <= previous:
                raise ChronologicalReplayError(
                    "observations must be strictly chronological"
                )

            previous = current

        self._events = tuple(
            BacktestObservation(
                index=index,
                timestamp=row["timestamp"],
                row=MappingProxyType(row),
            )
            for index, row in enumerate(copied)
        )

    def __iter__(self):
        return iter(self._events)

    def __len__(self):
        return len(self._events)