from dataclasses import asdict, dataclass, replace
import hashlib
import json

from python.advanced_backtest_engine import (
    AdvancedBacktestEngine,
    AdvancedBacktestResult,
)
from python.advanced_backtest_models import AdvancedBacktestConfig

BACKTEST_BATCH_VERSION = "advanced_backtest_batch_v1"


def _canonical_json(value) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def fingerprint_batch_payload(payload: dict) -> str:
    return hashlib.sha256(
        _canonical_json(payload)
    ).hexdigest()


@dataclass(frozen=True)
class SeededBacktestResult:
    seed: int
    result: AdvancedBacktestResult


@dataclass(frozen=True)
class BacktestBatchResult:
    version: str
    batch_id: str
    batch_fingerprint: str
    dataset_id: str
    base_config: AdvancedBacktestConfig
    seeds: tuple[int, ...]
    results: tuple[SeededBacktestResult, ...]


class BacktestBatchRunner:
    def __init__(self, engine=None):
        self.engine = engine or AdvancedBacktestEngine()

    def run(
        self,
        *,
        dataset_id: str,
        rows,
        base_config: AdvancedBacktestConfig,
        seeds,
    ) -> BacktestBatchResult:
        seed_values = tuple(int(seed) for seed in seeds)

        if not seed_values:
            raise ValueError("at least one seed required")

        if len(set(seed_values)) != len(seed_values):
            raise ValueError("duplicate seeds are not allowed")

        results = tuple(
            SeededBacktestResult(
                seed=seed,
                result=self.engine.run(
                    dataset_id=dataset_id,
                    rows=rows,
                    config=replace(
                        base_config,
                        simulation_seed=seed,
                    ),
                ),
            )
            for seed in seed_values
        )

        payload = {
            "version": BACKTEST_BATCH_VERSION,
            "dataset_id": dataset_id,
            "base_config": asdict(base_config),
            "seeds": seed_values,
            "results": [
                asdict(item)
                for item in results
            ],
        }

        fingerprint = fingerprint_batch_payload(
            payload
        )

        return BacktestBatchResult(
            version=BACKTEST_BATCH_VERSION,
            batch_id="abb_" + fingerprint[:24],
            batch_fingerprint=fingerprint,
            dataset_id=dataset_id,
            base_config=base_config,
            seeds=seed_values,
            results=results,
        )