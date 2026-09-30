from dataclasses import asdict
from dataclasses import dataclass
import hashlib
import json
from typing import Any
from typing import Callable


STRESS_BATCH_VERSION = (
    "stress_batch_v1"
)


@dataclass(frozen=True)
class SeedStressResult:
    seed: int
    result: Any


@dataclass(frozen=True)
class StressBatch:
    batch_id: str
    results: tuple[
        SeedStressResult,
        ...,
    ]
    fingerprint: str


def _normalize(
    value,
):
    if hasattr(
        value,
        "__dataclass_fields__",
    ):
        return {
            key: _normalize(item)
            for key, item
            in asdict(value).items()
        }

    if isinstance(
        value,
        dict,
    ):
        return {
            str(key): _normalize(item)
            for key, item
            in value.items()
        }

    if isinstance(
        value,
        (list, tuple),
    ):
        return [
            _normalize(item)
            for item in value
        ]

    return value


def run_seed_batch(
    seeds,
    evaluator: Callable[
        [int],
        Any,
    ],
) -> StressBatch:
    seeds = tuple(
        int(seed)
        for seed in seeds
    )

    if (
        len(set(seeds))
        != len(seeds)
    ):
        raise ValueError(
            "seeds must be unique"
        )

    results = tuple(
        SeedStressResult(
            seed=seed,
            result=evaluator(seed),
        )
        for seed in seeds
    )

    payload = _normalize(
        results
    )

    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()

    fingerprint = hashlib.sha256(
        encoded
    ).hexdigest()

    return StressBatch(
        batch_id=(
            "sfb_"
            + fingerprint[:24]
        ),
        results=results,
        fingerprint=fingerprint,
    )
