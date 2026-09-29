from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from python.champion_config_store import (
    CHAMPION_CONFIG_PATH,
    ChampionConfigStoreError,
    build_champion_config,
    load_champion_config,
    validate_champion_config,
)
from python.champion_promotion_contract import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
    AUTOMATIC_ROLLBACK_ALLOWED,
    REAL_MONEY_EXECUTION_ALLOWED,
    UNATTENDED_PROMOTION_ALLOWED,
)


CHAMPION_RUNTIME_CONFIG_VERSION = (
    "champion_runtime_config_v1"
)

RUNTIME_SOURCE_CANONICAL = (
    "canonical_champion_store"
)

RUNTIME_SOURCE_LEGACY = (
    "legacy_fallback"
)


class ChampionRuntimeConfigError(RuntimeError):
    """Raised when runtime Champion state is unsafe."""


def _assert_runtime_safety_contract() -> None:
    if (
        AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        or UNATTENDED_PROMOTION_ALLOWED
        or REAL_MONEY_EXECUTION_ALLOWED
        or AUTOMATIC_ROLLBACK_ALLOWED
    ):
        raise ChampionRuntimeConfigError(
            "Unsafe Champion runtime contract detected."
        )


def _runtime_record(
    champion: dict[str, Any],
    *,
    source: str,
    canonical_config_present: bool,
) -> dict[str, Any]:
    try:
        validated = validate_champion_config(
            deepcopy(champion)
        )
    except Exception as error:
        raise ChampionRuntimeConfigError(
            "Champion configuration failed "
            "runtime validation."
        ) from error

    return {
        "runtime_config_version": (
            CHAMPION_RUNTIME_CONFIG_VERSION
        ),
        "source": source,
        "canonical_config_present": (
            canonical_config_present
        ),
        "champion_version": validated[
            "champion_version"
        ],
        "parameters": deepcopy(
            validated["parameters"]
        ),
        "parameters_fingerprint": validated[
            "parameters_fingerprint"
        ],
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "automatic_rollback_allowed": False,
        "champion_mutation_performed": False,
    }


def resolve_runtime_champion_config(
    *,
    legacy_champion_version: str,
    legacy_parameters: dict[str, Any],
    champion_path: Path = CHAMPION_CONFIG_PATH,
) -> dict[str, Any]:
    """Resolve the read-only Champion used by simulation runtime.

    The persisted canonical Champion is authoritative.

    Legacy values are used only when the canonical store does
    not yet exist. Invalid/corrupt canonical state fails closed.
    """

    _assert_runtime_safety_contract()

    try:
        canonical = load_champion_config(
            Path(champion_path)
        )
    except Exception as error:
        raise ChampionRuntimeConfigError(
            "Canonical Champion configuration is "
            "unsafe for runtime use."
        ) from error

    if canonical is not None:
        return _runtime_record(
            canonical,
            source=RUNTIME_SOURCE_CANONICAL,
            canonical_config_present=True,
        )

    try:
        legacy = build_champion_config(
            legacy_champion_version,
            legacy_parameters,
        )
    except Exception as error:
        raise ChampionRuntimeConfigError(
            "Legacy Champion fallback is invalid."
        ) from error

    return _runtime_record(
        legacy,
        source=RUNTIME_SOURCE_LEGACY,
        canonical_config_present=False,
    )