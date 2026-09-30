from collections import deque


BOUNDED_SOAK_EVIDENCE_VERSION = (
    "bounded_soak_evidence_v1"
)


class BoundedSoakEvidence:
    def __init__(self, max_items):
        if (
            not isinstance(max_items, int)
            or isinstance(max_items, bool)
            or max_items <= 0
        ):
            raise ValueError(
                "max_items must be positive"
            )

        self.max_items = max_items

        self._items = deque(
            maxlen=max_items
        )

        self.total_seen = 0

    def append(self, item):
        self.total_seen += 1
        self._items.append(item)

    def snapshot(self):
        return tuple(
            self._items
        )

    def __len__(self):
        return len(
            self._items
        )
