"""Phase 7 Step 17: verified read-only legacy backtest data bridge.

The current project does not expose an executable backtest engine.
Its existing backtesting interface is the legacy dataset contract
declared by BACKTEST_COMPATIBILITY_FIELDS.

This module connects verified Phase 7 historical datasets to that
existing data contract without creating trading, wallet, strategy,
Champion, or execution authority.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
from typing import Any

from python.historical_data_quality import (
    LEGACY_BACKTEST_PROFILE,
    QUALITY_PROFILES,
)
from python.historical_dataset_storage import (
    HistoricalDatasetStore,
)
from python.historical_dataset_verifier import (
    HistoricalDatasetVerifier,
)
from python.historical_observation_schema import (
    BACKTEST_COMPATIBILITY_FIELDS,
)


HISTORICAL_BACKTEST_BRIDGE_VERSION = (
    "historical_backtest_bridge_v1"
)


class HistoricalBacktestBridgeError(RuntimeError):
    """Historical data cannot safely enter the legacy contract."""


class HistoricalBacktestBridge:
    """
    Read-only bridge from verified Phase 7 historical datasets to
    the project's existing legacy backtest dataset contract.

    Source datasets are verified before use and are never modified.

    Missing compatibility fields fail closed and are never
    fabricated.

    This class intentionally does not execute a backtest because the
    current project exposes no executable backtesting API.
    """

    version = HISTORICAL_BACKTEST_BRIDGE_VERSION

    def __init__(
        self,
        store: HistoricalDatasetStore,
    ) -> None:
        if not isinstance(
            store,
            HistoricalDatasetStore,
        ):
            raise TypeError(
                "store must be HistoricalDatasetStore"
            )

        self.store = store

    @property
    def compatibility_fields(
        self,
    ) -> tuple[str, ...]:
        return tuple(
            BACKTEST_COMPATIBILITY_FIELDS
        )

    @property
    def quality_profile(
        self,
    ) -> str:
        return LEGACY_BACKTEST_PROFILE

    def load_rows(
        self,
        dataset_id: str,
    ) -> tuple[dict[str, Any], ...]:
        """
        Load a stored dataset, verify its integrity, enforce the
        existing legacy backtest field contract, and return a
        deterministic read-only compatibility representation.
        """

        stored = self.store.load(
            dataset_id
        )

        HistoricalDatasetVerifier().verify(
            stored
        )

        observations = stored.document.get(
            "observations"
        )

        if not isinstance(
            observations,
            list,
        ):
            raise HistoricalBacktestBridgeError(
                "stored observations are unavailable"
            )

        required_profile_fields = set(
            QUALITY_PROFILES[
                LEGACY_BACKTEST_PROFILE
            ]
        )

        compatibility_fields = tuple(
            BACKTEST_COMPATIBILITY_FIELDS
        )

        if not set(
            compatibility_fields
        ).issubset(
            required_profile_fields
        ):
            raise HistoricalBacktestBridgeError(
                "legacy quality profile no longer contains "
                "the complete backtest compatibility contract"
            )

        rows: list[
            dict[str, Any]
        ] = []

        for index, observation in enumerate(
            observations
        ):
            if not isinstance(
                observation,
                dict,
            ):
                raise HistoricalBacktestBridgeError(
                    f"observation {index} is not a mapping"
                )

            missing = [
                field
                for field
                in compatibility_fields
                if observation.get(field) is None
            ]

            if missing:
                raise HistoricalBacktestBridgeError(
                    f"observation {index} is not "
                    f"legacy-backtest compatible; missing: "
                    f"{', '.join(missing)}"
                )

            row = {
                field: observation[field]
                for field
                in compatibility_fields
            }

            rows.append(
                row
            )

        if not rows:
            raise HistoricalBacktestBridgeError(
                "historical dataset contains zero observations"
            )

        return tuple(
            rows
        )

    def export_json(
        self,
        dataset_id: str,
        output_path: str | Path,
        *,
        overwrite: bool = False,
    ) -> Path:
        """
        Export verified compatibility rows as deterministic JSON.

        The source historical dataset remains read-only.

        Existing output files fail closed unless overwrite=True is
        explicitly supplied by the caller.
        """

        rows = self.load_rows(
            dataset_id
        )

        output_path = Path(
            output_path
        )

        if (
            output_path.exists()
            and not overwrite
        ):
            raise HistoricalBacktestBridgeError(
                f"output already exists: {output_path}"
            )

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        encoded = (
            json.dumps(
                list(rows),
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            )
            + "\n"
        ).encode(
            "utf-8"
        )

        file_descriptor, raw_temp_path = (
            tempfile.mkstemp(
                prefix=f".{output_path.name}.",
                suffix=".tmp",
                dir=output_path.parent,
            )
        )

        temp_path = Path(
            raw_temp_path
        )

        try:
            with os.fdopen(
                file_descriptor,
                "wb",
            ) as handle:
                handle.write(
                    encoded
                )

                handle.flush()

                os.fsync(
                    handle.fileno()
                )

            os.replace(
                temp_path,
                output_path,
            )

        finally:
            if temp_path.exists():
                temp_path.unlink()

        return output_path


__all__ = [
    "HISTORICAL_BACKTEST_BRIDGE_VERSION",
    "HistoricalBacktestBridgeError",
    "HistoricalBacktestBridge",
]