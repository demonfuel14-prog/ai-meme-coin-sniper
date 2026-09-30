from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import Mapping, Sequence

from python.chronological_replay import ChronologicalReplay

MULTI_TOKEN_REPLAY_VERSION = "multi_token_chronological_replay_v1"


class MultiTokenReplayError(ValueError):
    pass


@dataclass(frozen=True)
class MultiTokenObservation:
    index: int
    timestamp: str
    address: str
    row: Mapping


def _parse_timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise MultiTokenReplayError("timestamp must use UTC Z format")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise MultiTokenReplayError("invalid timestamp") from exc


class MultiTokenChronologicalReplay:
    def __init__(self, rows: Sequence[Mapping]):
        if not rows:
            raise MultiTokenReplayError("replay requires observations")

        validated = []
        seen = set()

        for original_index, row in enumerate(rows):
            try:
                event = list(
                    ChronologicalReplay([row])
                )[0]
            except Exception as exc:
                raise MultiTokenReplayError(
                    f"invalid observation at index {original_index}: {exc}"
                ) from exc

            copied = deepcopy(dict(event.row))
            identity = (
                copied["address"],
                copied["timestamp"],
            )

            if identity in seen:
                raise MultiTokenReplayError(
                    "duplicate token/timestamp observation"
                )

            seen.add(identity)

            validated.append(
                (
                    _parse_timestamp(copied["timestamp"]),
                    copied["address"],
                    original_index,
                    copied,
                )
            )

        validated.sort(
            key=lambda item: (
                item[0],
                item[1],
                item[2],
            )
        )

        self._events = tuple(
            MultiTokenObservation(
                index=index,
                timestamp=item[3]["timestamp"],
                address=item[3]["address"],
                row=MappingProxyType(item[3]),
            )
            for index, item in enumerate(validated)
        )

    def __iter__(self):
        return iter(self._events)

    def __len__(self):
        return len(self._events)