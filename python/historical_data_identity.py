"""Phase 7 Step 11: deterministic token and dataset identity."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any

from python.historical_data_quality import HistoricalDataQualityResult

HISTORICAL_DATASET_IDENTITY_VERSION = "historical_dataset_identity_v1"


class HistoricalDatasetIdentityError(ValueError):
    pass


@dataclass(frozen=True)
class HistoricalTokenIdentity:
    chain_id: str
    token_address: str
    pair_address: str

    @property
    def token_key(self) -> str:
        return f"{self.chain_id}:{self.token_address}"

    @property
    def pair_key(self) -> str:
        return f"{self.chain_id}:{self.pair_address}"


@dataclass(frozen=True)
class HistoricalDatasetIdentity:
    identity_version: str
    dataset_id: str
    content_sha256: str
    token: HistoricalTokenIdentity
    schema_version: str
    quality_profile: str
    observation_count: int
    first_timestamp: str
    last_timestamp: str


def _canonical_json(value: Any) -> bytes:
    try:
        encoded = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise HistoricalDatasetIdentityError(
            "dataset cannot be deterministically serialized"
        ) from exc

    return encoded.encode("utf-8")


class HistoricalDatasetIdentityBuilder:
    version = HISTORICAL_DATASET_IDENTITY_VERSION

    def build(
        self,
        quality: HistoricalDataQualityResult,
    ) -> HistoricalDatasetIdentity:
        if not isinstance(quality, HistoricalDataQualityResult):
            raise TypeError(
                "quality must be HistoricalDataQualityResult"
            )

        if not quality.observations:
            raise HistoricalDatasetIdentityError(
                "cannot fingerprint an empty historical dataset"
            )

        first = quality.observations[0]

        chain_id = str(first["chain_id"])
        token_address = str(first["address"])
        pair_address = str(first["pair_address"])
        schema_version = str(first["schema_version"])

        for index, observation in enumerate(quality.observations):
            identity = (
                str(observation["chain_id"]),
                str(observation["address"]),
                str(observation["pair_address"]),
                str(observation["schema_version"]),
            )

            expected = (
                chain_id,
                token_address,
                pair_address,
                schema_version,
            )

            if identity != expected:
                raise HistoricalDatasetIdentityError(
                    f"mixed token/pair/schema identity at observation {index}"
                )

        token = HistoricalTokenIdentity(
            chain_id=chain_id,
            token_address=token_address,
            pair_address=pair_address,
        )

        fingerprint_payload = {
            "identity_version": self.version,
            "token": {
                "chain_id": token.chain_id,
                "token_address": token.token_address,
                "pair_address": token.pair_address,
            },
            "schema_version": schema_version,
            "quality_profile": quality.quality_profile,
            "observations": list(quality.observations),
        }

        digest = hashlib.sha256(
            _canonical_json(fingerprint_payload)
        ).hexdigest()

        return HistoricalDatasetIdentity(
            identity_version=self.version,
            dataset_id=f"hds_{digest[:24]}",
            content_sha256=digest,
            token=token,
            schema_version=schema_version,
            quality_profile=quality.quality_profile,
            observation_count=len(quality.observations),
            first_timestamp=str(
                quality.observations[0]["timestamp"]
            ),
            last_timestamp=str(
                quality.observations[-1]["timestamp"]
            ),
        )


__all__ = [
    "HISTORICAL_DATASET_IDENTITY_VERSION",
    "HistoricalDatasetIdentityError",
    "HistoricalTokenIdentity",
    "HistoricalDatasetIdentity",
    "HistoricalDatasetIdentityBuilder",
]