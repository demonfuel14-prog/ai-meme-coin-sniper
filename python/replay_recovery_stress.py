from dataclasses import dataclass
import hashlib
import json


REPLAY_RECOVERY_STRESS_VERSION = (
    "replay_recovery_stress_v1"
)


def _canonical(
    value,
) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()


def fingerprint_events(
    events,
) -> str:
    return hashlib.sha256(
        _canonical(
            list(events)
        )
    ).hexdigest()


@dataclass(frozen=True)
class ReplayCheckpoint:
    next_index: int
    prefix_fingerprint: str


def create_checkpoint(
    events,
    next_index: int,
) -> ReplayCheckpoint:
    events = tuple(events)

    if not 0 <= next_index <= len(events):
        raise ValueError(
            "next_index out of range"
        )

    return ReplayCheckpoint(
        next_index=next_index,
        prefix_fingerprint=(
            fingerprint_events(
                events[:next_index]
            )
        ),
    )


def resume_events(
    events,
    checkpoint: ReplayCheckpoint,
):
    events = tuple(events)

    actual = fingerprint_events(
        events[:checkpoint.next_index]
    )

    if (
        actual
        != checkpoint.prefix_fingerprint
    ):
        raise ValueError(
            "replay prefix drift detected"
        )

    return events[
        checkpoint.next_index:
    ]
