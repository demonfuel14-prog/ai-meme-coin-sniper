from dataclasses import dataclass
import hashlib
import json


PAPER_SOAK_ENSEMBLE_VERSION = (
    "paper_soak_ensemble_v1"
)


@dataclass(frozen=True)
class PaperSoakSeedResult:
    seed: int
    result: object


@dataclass(frozen=True)
class PaperSoakEnsemble:
    fingerprint: str
    results: tuple[PaperSoakSeedResult, ...]


def run_paper_soak_ensemble(
    seeds,
    evaluator,
):
    seeds = tuple(
        int(seed)
        for seed in seeds
    )

    if not seeds:
        raise ValueError(
            "at least one seed required"
        )

    if len(set(seeds)) != len(seeds):
        raise ValueError(
            "seeds must be unique"
        )

    if not callable(evaluator):
        raise TypeError(
            "evaluator must be callable"
        )

    results = tuple(
        PaperSoakSeedResult(
            seed=seed,
            result=evaluator(seed),
        )
        for seed in seeds
    )

    payload = [
        {
            "seed": item.seed,
            "result": item.result,
        }
        for item in results
    ]

    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")

    fingerprint = hashlib.sha256(
        encoded
    ).hexdigest()

    return PaperSoakEnsemble(
        fingerprint=fingerprint,
        results=results,
    )
