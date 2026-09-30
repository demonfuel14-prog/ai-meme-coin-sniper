from dataclasses import asdict, dataclass, replace
import hashlib
import json

from python.regime_backtest import RegimeBacktestRunner

REGIME_BATCH_VERSION = "market_regime_batch_v1"


def _canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


@dataclass(frozen=True)
class SeededRegimeEvidence:
    seed: int
    evidence: object


@dataclass(frozen=True)
class RegimeBatchResult:
    version: str
    batch_id: str
    fingerprint: str
    dataset_id: str
    seeds: tuple[int, ...]
    results: tuple[SeededRegimeEvidence, ...]


class RegimeBatchRunner:
    version = REGIME_BATCH_VERSION

    def run(
        self,
        *,
        dataset_id,
        rows,
        base_config,
        seeds,
        regime_config=None,
    ):
        seeds = tuple(int(seed) for seed in seeds)

        if not seeds:
            raise ValueError("at least one seed required")

        if len(set(seeds)) != len(seeds):
            raise ValueError("duplicate seeds are not allowed")

        results = tuple(
            SeededRegimeEvidence(
                seed=seed,
                evidence=RegimeBacktestRunner().run(
                    dataset_id=dataset_id,
                    rows=rows,
                    config=replace(
                        base_config,
                        simulation_seed=seed,
                    ),
                    regime_config=regime_config,
                ),
            )
            for seed in seeds
        )

        payload = {
            "version": self.version,
            "dataset_id": dataset_id,
            "seeds": seeds,
            "results": [
                asdict(item)
                for item in results
            ],
        }

        fingerprint = hashlib.sha256(
            _canonical(payload)
        ).hexdigest()

        return RegimeBatchResult(
            version=self.version,
            batch_id="mrb_" + fingerprint[:24],
            fingerprint=fingerprint,
            dataset_id=dataset_id,
            seeds=seeds,
            results=results,
        )
