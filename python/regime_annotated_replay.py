from dataclasses import dataclass
from typing import Mapping

from python.market_regime_classifier import (
    MarketRegimeClassifier,
    MarketRegimeSnapshot,
)
from python.multi_token_chronological_replay import (
    MultiTokenChronologicalReplay,
)

REGIME_ANNOTATED_REPLAY_VERSION = "regime_annotated_replay_v1"


@dataclass(frozen=True)
class RegimeAnnotatedEvent:
    index: int
    timestamp: str
    address: str
    row: Mapping
    regime: MarketRegimeSnapshot


class RegimeAnnotatedReplay:
    version = REGIME_ANNOTATED_REPLAY_VERSION

    def __init__(self, rows, *, classifier=None):
        classifier = classifier or MarketRegimeClassifier()

        regimes = classifier.classify(rows)

        regime_map = {
            (item.address, item.timestamp): item
            for item in regimes
        }

        events = []

        for event in MultiTokenChronologicalReplay(rows):
            key = (event.address, event.timestamp)

            if key not in regime_map:
                raise ValueError(
                    "regime snapshot missing for replay event"
                )

            events.append(
                RegimeAnnotatedEvent(
                    index=event.index,
                    timestamp=event.timestamp,
                    address=event.address,
                    row=event.row,
                    regime=regime_map[key],
                )
            )

        self._events = tuple(events)

    def __iter__(self):
        return iter(self._events)

    def __len__(self):
        return len(self._events)
