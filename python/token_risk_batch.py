from dataclasses import asdict, dataclass, replace
import hashlib
import json

from python.token_risk_backtest import TokenRiskBacktestRunner

TOKEN_RISK_BATCH_VERSION = "token_risk_batch_v1"


def _canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


@dataclass(frozen=True)
class SeededTokenRiskResult:
    seed: int
    evidence: object


@dataclass(frozen=True)
class TokenRiskBatchResult:
    version: str
    batch_id: str
    fingerprint: str
    dataset_id: str
    seeds: tuple[int, ...]
    results: tuple[SeededTokenRiskResult, ...]


class TokenRiskBatchRunner:
    version = TOKEN_RISK_BATCH_VERSION

    def run(
        self,
        *,
        dataset_id,
        rows,
        base_config,
        seeds,
        risk_config=None,
    ):
        seeds = tuple(int(seed) for seed in seeds)

        if not seeds:
            raise ValueError("at least one seed required")

        if len(set(seeds)) != len(seeds):
            raise ValueError("duplicate seeds not allowed")

        results = tuple(
            SeededTokenRiskResult(
                seed=seed,
                evidence=TokenRiskBacktestRunner().run(
                    dataset_id=dataset_id,
                    rows=rows,
                    config=replace(
                        base_config,
                        simulation_seed=seed,
                    ),
                    risk_config=risk_config,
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

        return TokenRiskBatchResult(
            version=self.version,
            batch_id="trb_" + fingerprint[:24],
            fingerprint=fingerprint,
            dataset_id=dataset_id,
            seeds=seeds,
            results=results,
        )
