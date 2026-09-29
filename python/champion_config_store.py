"""Canonical Champion configuration persistence for Phase 5.

The store contains one authoritative Champion version and one complete,
validated strategy-parameter snapshot.

This module does not perform promotion. Step 3 provides initialization,
validation, integrity checking, and atomic persistence only.
"""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from python.storage_paths import data_path
from python.strategy_parameter_registry import (
    StrategyParameterValidationError,
    validate_strategy_parameters,
)


CHAMPION_CONFIG_STORE_VERSION = (
    "champion_config_store_v1"
)

CHAMPION_CONFIG_PATH = data_path(
    "champion_config.json"
)


class ChampionConfigStoreError(RuntimeError):
    """Raised when Champion configuration cannot be handled safely."""


def _validate_champion_version(
    champion_version: Any,
) -> str:
    if (
        not isinstance(champion_version, str)
        or not champion_version.strip()
        or champion_version != champion_version.strip()
    ):
        raise ChampionConfigStoreError(
            "Champion version must be a non-empty "
            "trimmed string."
        )

    return champion_version


def _validate_complete_parameters(
    parameters: Any,
) -> dict[str, Any]:
    try:
        validated = validate_strategy_parameters(
            parameters,
            require_all=True,
        )
    except (
        StrategyParameterValidationError,
        TypeError,
        ValueError,
    ) as error:
        raise ChampionConfigStoreError(
            "Champion configuration requires a "
            "complete valid strategy parameter set."
        ) from error

    return dict(validated)


def build_parameter_fingerprint(
    parameters: dict[str, Any],
) -> str:
    """Return the canonical SHA-256 fingerprint for a full config."""

    validated = _validate_complete_parameters(
        parameters
    )

    try:
        payload = json.dumps(
            validated,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (
        TypeError,
        ValueError,
    ) as error:
        raise ChampionConfigStoreError(
            "Champion parameters cannot be fingerprinted."
        ) from error

    return hashlib.sha256(
        payload
    ).hexdigest()


def build_champion_config(
    champion_version: str,
    parameters: dict[str, Any],
) -> dict[str, Any]:
    """Build one validated canonical Champion record."""

    version = _validate_champion_version(
        champion_version
    )

    validated_parameters = (
        _validate_complete_parameters(
            parameters
        )
    )

    return {
        "store_version": (
            CHAMPION_CONFIG_STORE_VERSION
        ),
        "champion_version": version,
        "parameters": deepcopy(
            validated_parameters
        ),
        "parameters_fingerprint": (
            build_parameter_fingerprint(
                validated_parameters
            )
        ),
    }


def validate_champion_config(
    record: Any,
) -> dict[str, Any]:
    """Validate shape, parameters, and integrity of a stored record."""

    if not isinstance(record, dict):
        raise ChampionConfigStoreError(
            "Champion configuration must be a JSON object."
        )

    expected_keys = {
        "store_version",
        "champion_version",
        "parameters",
        "parameters_fingerprint",
    }

    if set(record) != expected_keys:
        raise ChampionConfigStoreError(
            "Champion configuration has an invalid schema."
        )

    if (
        record.get("store_version")
        != CHAMPION_CONFIG_STORE_VERSION
    ):
        raise ChampionConfigStoreError(
            "Champion configuration store version "
            "is unsupported."
        )

    champion_version = (
        _validate_champion_version(
            record.get("champion_version")
        )
    )

    parameters = (
        _validate_complete_parameters(
            record.get("parameters")
        )
    )

    fingerprint = record.get(
        "parameters_fingerprint"
    )

    if (
        not isinstance(fingerprint, str)
        or len(fingerprint) != 64
        or any(
            character not in "0123456789abcdef"
            for character in fingerprint
        )
    ):
        raise ChampionConfigStoreError(
            "Champion parameter fingerprint is invalid."
        )

    expected_fingerprint = (
        build_parameter_fingerprint(
            parameters
        )
    )

    if fingerprint != expected_fingerprint:
        raise ChampionConfigStoreError(
            "Champion configuration integrity "
            "check failed."
        )

    return {
        "store_version": (
            CHAMPION_CONFIG_STORE_VERSION
        ),
        "champion_version": champion_version,
        "parameters": deepcopy(parameters),
        "parameters_fingerprint": fingerprint,
    }


def load_champion_config(
    path: Path = CHAMPION_CONFIG_PATH,
) -> dict[str, Any] | None:
    """Load the canonical Champion record, failing closed on corruption."""

    config_path = Path(path)

    if not config_path.exists():
        return None

    try:
        with config_path.open(
            "r",
            encoding="utf-8",
        ) as file:
            record = json.load(file)
    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
    ) as error:
        raise ChampionConfigStoreError(
            "Champion configuration could not "
            "be loaded safely."
        ) from error

    return deepcopy(
        validate_champion_config(
            record
        )
    )


def _atomic_write_new_config(
    path: Path,
    record: dict[str, Any],
) -> None:
    """Atomically create the initial canonical store.

    Step 3 intentionally refuses to overwrite an existing Champion.
    Protected replacement belongs to the later promotion transaction.
    """

    config_path = Path(path)

    if config_path.exists():
        raise ChampionConfigStoreError(
            "Champion configuration already exists."
        )

    config_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=config_path.parent,
            prefix=f".{config_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as file:
            temp_path = Path(file.name)

            json.dump(
                record,
                file,
                indent=2,
                allow_nan=False,
            )

            file.write("\n")
            file.flush()
            os.fsync(file.fileno())

        if config_path.exists():
            raise ChampionConfigStoreError(
                "Champion configuration appeared "
                "during initialization."
            )

        os.replace(
            temp_path,
            config_path,
        )

        temp_path = None

    except ChampionConfigStoreError:
        if temp_path is not None:
            try:
                temp_path.unlink(
                    missing_ok=True
                )
            except OSError:
                pass

        raise

    except (
        OSError,
        TypeError,
        ValueError,
    ) as error:
        if temp_path is not None:
            try:
                temp_path.unlink(
                    missing_ok=True
                )
            except OSError:
                pass

        raise ChampionConfigStoreError(
            "Champion configuration could not "
            "be persisted safely."
        ) from error


def initialize_champion_config(
    champion_version: str,
    parameters: dict[str, Any],
    *,
    path: Path = CHAMPION_CONFIG_PATH,
) -> dict[str, Any]:
    """Create the canonical Champion store exactly once.

    If an identical record already exists, initialization is idempotent.
    A conflicting existing Champion fails closed.
    """

    requested = build_champion_config(
        champion_version,
        parameters,
    )

    config_path = Path(path)

    existing = load_champion_config(
        config_path
    )

    if existing is not None:
        if existing == requested:
            return deepcopy(existing)

        raise ChampionConfigStoreError(
            "Cannot initialize Champion store: "
            "a different Champion already exists."
        )

    _atomic_write_new_config(
        config_path,
        requested,
    )

    persisted = load_champion_config(
        config_path
    )

    if persisted != requested:
        raise ChampionConfigStoreError(
            "Persisted Champion configuration "
            "does not match the requested record."
        )

    return deepcopy(persisted)

def replace_champion_config_atomically(
    expected_champion_version,
    expected_parameters_fingerprint,
    champion_version,
    parameters,
    *,
    path=CHAMPION_CONFIG_PATH,
):
    """Atomically replace the canonical Champion using compare-and-swap.

    The existing Champion must exactly match the expected version and
    parameter fingerprint both before staging and immediately before the
    atomic os.replace call.

    A failed replacement preserves the previous canonical Champion.
    """

    config_path = Path(path)

    current = load_champion_config(
        config_path
    )

    if current is None:
        raise ChampionConfigStoreError(
            "Cannot replace missing canonical "
            "Champion configuration."
        )

    if (
        current["champion_version"]
        != expected_champion_version
    ):
        raise ChampionConfigStoreError(
            "Canonical Champion version changed "
            "before atomic replacement."
        )

    if (
        current["parameters_fingerprint"]
        != expected_parameters_fingerprint
    ):
        raise ChampionConfigStoreError(
            "Canonical Champion parameters changed "
            "before atomic replacement."
        )

    candidate = build_champion_config(
        champion_version,
        parameters,
    )

    if candidate == current:
        raise ChampionConfigStoreError(
            "Atomic Champion replacement cannot "
            "replace the Champion with itself."
        )

    config_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=config_path.parent,
            prefix=f".{config_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_path = Path(
                temp_file.name
            )

            json.dump(
                candidate,
                temp_file,
                indent=2,
                sort_keys=True,
                allow_nan=False,
            )

            temp_file.write("\n")
            temp_file.flush()

            os.fsync(
                temp_file.fileno()
            )

        try:
            staged_record = json.loads(
                temp_path.read_text(
                    encoding="utf-8"
                )
            )
        except (
            OSError,
            json.JSONDecodeError,
        ) as exc:
            raise ChampionConfigStoreError(
                "Staged Champion configuration "
                "could not be verified."
            ) from exc

        validate_champion_config(
            staged_record
        )

        if staged_record != candidate:
            raise ChampionConfigStoreError(
                "Staged Champion configuration "
                "does not match candidate."
            )

        # Re-read immediately before commit.
        # This narrows the stale-write window and
        # makes the operation compare-and-swap.
        latest = load_champion_config(
            config_path
        )

        if latest is None:
            raise ChampionConfigStoreError(
                "Canonical Champion disappeared "
                "before atomic replacement."
            )

        if (
            latest["champion_version"]
            != expected_champion_version
        ):
            raise ChampionConfigStoreError(
                "Canonical Champion version changed "
                "during promotion."
            )

        if (
            latest["parameters_fingerprint"]
            != expected_parameters_fingerprint
        ):
            raise ChampionConfigStoreError(
                "Canonical Champion parameters "
                "changed during promotion."
            )

        os.replace(
            temp_path,
            config_path,
        )

        temp_path = None

    except ChampionConfigStoreError:
        raise

    except (
        OSError,
        TypeError,
        ValueError,
    ) as exc:
        raise ChampionConfigStoreError(
            "Atomic Champion replacement failed."
        ) from exc

    finally:
        if (
            temp_path is not None
            and temp_path.exists()
        ):
            try:
                temp_path.unlink()
            except OSError:
                pass

    return candidate
