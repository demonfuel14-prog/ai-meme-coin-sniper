"""Phase 7 Step 18: read-only historical dataset dashboard status."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from python.historical_dataset_storage import (
    HistoricalDatasetStore,
)
from python.historical_dataset_verifier import (
    HistoricalDatasetVerifier,
)
from python.historical_observation_schema import (
    BACKTEST_COMPATIBILITY_FIELDS,
)
from python.storage_paths import DATA_DIR


HISTORICAL_DATA_STATUS_VERSION = (
    "historical_data_status_v1"
)

DEFAULT_HISTORICAL_DATASET_DIR = (
    DATA_DIR / "historical_datasets"
)


def _empty_status() -> dict[str, Any]:
    return {
        "version": HISTORICAL_DATA_STATUS_VERSION,
        "read_only": True,
        "status": "NO_DATASETS",
        "dataset_count": 0,
        "verified_count": 0,
        "invalid_count": 0,
        "total_observations": 0,
        "legacy_backtest_ready_count": 0,
        "feature_available_counts": {},
        "datasets": [],
    }


def _backtest_compatibility(
    observations: list[Any],
) -> tuple[bool, list[str]]:
    missing: set[str] = set()

    if not observations:
        return False, list(
            BACKTEST_COMPATIBILITY_FIELDS
        )

    for observation in observations:
        if not isinstance(
            observation,
            dict,
        ):
            return False, list(
                BACKTEST_COMPATIBILITY_FIELDS
            )

        for field in BACKTEST_COMPATIBILITY_FIELDS:
            if observation.get(field) is None:
                missing.add(
                    field
                )

    return (
        not missing,
        sorted(missing),
    )


def _verified_dataset_summary(
    stored: Any,
) -> dict[str, Any]:
    document = stored.document

    identity = document.get(
        "identity",
        {},
    )

    quality = document.get(
        "quality",
        {},
    )

    provenance = document.get(
        "provenance"
    )

    observations = document.get(
        "observations",
        [],
    )

    if not isinstance(
        identity,
        dict,
    ):
        identity = {}

    if not isinstance(
        quality,
        dict,
    ):
        quality = {}

    if not isinstance(
        observations,
        list,
    ):
        observations = []

    token = identity.get(
        "token",
        {},
    )

    if not isinstance(
        token,
        dict,
    ):
        token = {}

    feature_counts = quality.get(
        "feature_available_counts",
        {},
    )

    if not isinstance(
        feature_counts,
        dict,
    ):
        feature_counts = {}

    clean_feature_counts = {}

    for key, value in sorted(
        feature_counts.items()
    ):
        if (
            isinstance(key, str)
            and isinstance(value, int)
            and not isinstance(value, bool)
            and value >= 0
        ):
            clean_feature_counts[key] = value

    (
        backtest_ready,
        missing_backtest_features,
    ) = _backtest_compatibility(
        observations
    )

    providers = sorted(
        {
            observation.get(
                "source_provider"
            )
            for observation in observations
            if (
                isinstance(
                    observation,
                    dict,
                )
                and isinstance(
                    observation.get(
                        "source_provider"
                    ),
                    str,
                )
                and observation.get(
                    "source_provider"
                )
            )
        }
    )

    provenance_present = (
        isinstance(
            provenance,
            dict,
        )
        and bool(
            provenance
        )
    )

    provenance_keys = (
        sorted(
            provenance.keys()
        )
        if provenance_present
        else []
    )

    return {
        "dataset_id": identity.get(
            "dataset_id"
        ),
        "verification_status": "VERIFIED",
        "schema_version": identity.get(
            "schema_version"
        ),
        "quality_profile": quality.get(
            "quality_profile"
        ),
        "observation_count": len(
            observations
        ),
        "first_timestamp": identity.get(
            "first_timestamp"
        ),
        "last_timestamp": identity.get(
            "last_timestamp"
        ),
        "chain_id": token.get(
            "chain_id"
        ),
        "token_address": token.get(
            "token_address"
        ),
        "pair_address": token.get(
            "pair_address"
        ),
        "source_providers": providers,
        "feature_available_counts": (
            clean_feature_counts
        ),
        "provenance_present": (
            provenance_present
        ),
        "provenance_keys": provenance_keys,
        "legacy_backtest_ready": (
            backtest_ready
        ),
        "missing_backtest_features": (
            missing_backtest_features
        ),
    }


def build_historical_data_status(
    dataset_root: str | Path | None = None,
) -> dict[str, Any]:
    """
    Build deterministic read-only status for stored historical
    datasets.

    This function never creates the dataset directory, writes a
    dataset, collects market data, executes a backtest, changes a
    strategy, or performs trading actions.
    """

    root = (
        Path(dataset_root)
        if dataset_root is not None
        else DEFAULT_HISTORICAL_DATASET_DIR
    )

    if not root.exists():
        return _empty_status()

    if not root.is_dir():
        result = _empty_status()

        result.update(
            status="DEGRADED",
            invalid_count=1,
        )

        return result

    dataset_paths = sorted(
        path
        for path in root.glob(
            "hds_*.json"
        )
        if path.is_file()
    )

    if not dataset_paths:
        return _empty_status()

    store = HistoricalDatasetStore(
        root
    )

    verifier = HistoricalDatasetVerifier()

    datasets: list[
        dict[str, Any]
    ] = []

    aggregate_features: dict[
        str,
        int,
    ] = {}

    verified_count = 0
    invalid_count = 0
    total_observations = 0
    legacy_ready_count = 0

    for path in dataset_paths:
        dataset_id = path.stem

        try:
            stored = store.load(
                dataset_id
            )

            verifier.verify(
                stored
            )

            summary = (
                _verified_dataset_summary(
                    stored
                )
            )

            # The filename is authoritative for the status view.
            summary["dataset_id"] = dataset_id

            verified_count += 1

            observation_count = summary.get(
                "observation_count",
                0,
            )

            if (
                isinstance(
                    observation_count,
                    int,
                )
                and not isinstance(
                    observation_count,
                    bool,
                )
                and observation_count >= 0
            ):
                total_observations += (
                    observation_count
                )

            if summary.get(
                "legacy_backtest_ready"
            ) is True:
                legacy_ready_count += 1

            feature_counts = summary.get(
                "feature_available_counts",
                {},
            )

            for field, count in (
                feature_counts.items()
            ):
                aggregate_features[field] = (
                    aggregate_features.get(
                        field,
                        0,
                    )
                    + count
                )

            datasets.append(
                summary
            )

        except Exception as exc:
            invalid_count += 1

            datasets.append(
                {
                    "dataset_id": dataset_id,
                    "verification_status": (
                        "INVALID"
                    ),
                    "error_type": (
                        type(exc).__name__
                    ),
                    "legacy_backtest_ready": (
                        False
                    ),
                }
            )

    overall_status = (
        "HEALTHY"
        if invalid_count == 0
        else "DEGRADED"
    )

    return {
        "version": (
            HISTORICAL_DATA_STATUS_VERSION
        ),
        "read_only": True,
        "status": overall_status,
        "dataset_count": len(
            dataset_paths
        ),
        "verified_count": verified_count,
        "invalid_count": invalid_count,
        "total_observations": (
            total_observations
        ),
        "legacy_backtest_ready_count": (
            legacy_ready_count
        ),
        "feature_available_counts": dict(
            sorted(
                aggregate_features.items()
            )
        ),
        "datasets": datasets,
    }


__all__ = [
    "HISTORICAL_DATA_STATUS_VERSION",
    "DEFAULT_HISTORICAL_DATASET_DIR",
    "build_historical_data_status",
]