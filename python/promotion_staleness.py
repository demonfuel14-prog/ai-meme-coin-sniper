"""Phase 5 stale-Champion protection.

This module proves that a promotion is still bound to the exact canonical
Champion baseline that the Challenger experiment began against.

It performs validation only. It never writes Champion state and never executes
a promotion or rollback.
"""

from __future__ import annotations

from typing import Any

from python.champion_config_store import (
    build_parameter_fingerprint,
    load_champion_config,
    validate_champion_config,
)


PROMOTION_STALENESS_VERSION = (
    "promotion_staleness_v1"
)

STALE_CHAMPION_STATUS_CURRENT = "CURRENT"


class StaleChampionError(RuntimeError):
    """Raised when a promotion targets an obsolete Champion baseline."""


def _require_mapping(
    value: Any,
    field_name: str,
) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise StaleChampionError(
            f"{field_name} must be a dictionary."
        )

    return value


def _require_nonempty_string(
    value: Any,
    field_name: str,
) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
    ):
        raise StaleChampionError(
            f"{field_name} must be a non-empty string."
        )

    return value


def _require_equal(
    actual: Any,
    expected: Any,
    field_name: str,
) -> None:
    if actual != expected:
        raise StaleChampionError(
            "Stale Champion detected: "
            f"{field_name} no longer matches "
            "the canonical Champion."
        )


def verify_champion_not_stale(
    *,
    experiment_result: dict[str, Any],
    proposal: dict[str, Any],
    promotion_request: dict[str, Any],
    champion_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fail closed unless every baseline still matches the current Champion."""

    experiment = _require_mapping(
        experiment_result,
        "experiment_result",
    )

    proposal_record = _require_mapping(
        proposal,
        "proposal",
    )

    request = _require_mapping(
        promotion_request,
        "promotion_request",
    )

    canonical = (
        load_champion_config()
        if champion_config is None
        else champion_config
    )

    canonical = _require_mapping(
        canonical,
        "champion_config",
    )

    try:
        valid_config = validate_champion_config(
            canonical
        )
    except Exception as exc:
        raise StaleChampionError(
            "Canonical Champion configuration "
            "is invalid."
        ) from exc

    if valid_config is False:
        raise StaleChampionError(
            "Canonical Champion configuration "
            "is invalid."
        )

    current_version = _require_nonempty_string(
        canonical.get("champion_version"),
        "canonical Champion version",
    )

    current_parameters = _require_mapping(
        canonical.get("parameters"),
        "canonical Champion parameters",
    )

    current_fingerprint = (
        _require_nonempty_string(
            canonical.get(
                "parameters_fingerprint"
            ),
            (
                "canonical Champion parameter "
                "fingerprint"
            ),
        )
    )

    calculated_current_fingerprint = (
        build_parameter_fingerprint(
            current_parameters
        )
    )

    _require_equal(
        current_fingerprint,
        calculated_current_fingerprint,
        "canonical Champion fingerprint",
    )

    experiment_version = (
        _require_nonempty_string(
            experiment.get(
                "champion_version"
            ),
            "experiment Champion version",
        )
    )

    proposal_version = (
        _require_nonempty_string(
            proposal_record.get(
                "champion_version"
            ),
            "proposal Champion version",
        )
    )

    request_version = (
        _require_nonempty_string(
            request.get(
                "from_champion_version"
            ),
            (
                "promotion request Champion "
                "version"
            ),
        )
    )

    _require_equal(
        experiment_version,
        current_version,
        "experiment Champion version",
    )

    _require_equal(
        proposal_version,
        current_version,
        "proposal Champion version",
    )

    _require_equal(
        request_version,
        current_version,
        "promotion request Champion version",
    )

    experiment_parameters = _require_mapping(
        experiment.get(
            "champion_parameters"
        ),
        "experiment Champion parameters",
    )

    proposal_parameters = _require_mapping(
        proposal_record.get(
            "current_parameters"
        ),
        "proposal Champion parameters",
    )

    request_parameters = _require_mapping(
        request.get(
            "from_parameters"
        ),
        (
            "promotion request Champion "
            "parameters"
        ),
    )

    _require_equal(
        experiment_parameters,
        current_parameters,
        "experiment Champion parameters",
    )

    _require_equal(
        proposal_parameters,
        current_parameters,
        "proposal Champion parameters",
    )

    _require_equal(
        request_parameters,
        current_parameters,
        "promotion request Champion parameters",
    )

    experiment_fingerprint = (
        build_parameter_fingerprint(
            experiment_parameters
        )
    )

    proposal_fingerprint = (
        build_parameter_fingerprint(
            proposal_parameters
        )
    )

    request_fingerprint = (
        _require_nonempty_string(
            request.get(
                "from_parameters_fingerprint"
            ),
            (
                "promotion request Champion "
                "fingerprint"
            ),
        )
    )

    _require_equal(
        experiment_fingerprint,
        current_fingerprint,
        "experiment Champion fingerprint",
    )

    _require_equal(
        proposal_fingerprint,
        current_fingerprint,
        "proposal Champion fingerprint",
    )

    _require_equal(
        request_fingerprint,
        current_fingerprint,
        "promotion request Champion fingerprint",
    )

    return {
        "staleness_version": (
            PROMOTION_STALENESS_VERSION
        ),
        "status": (
            STALE_CHAMPION_STATUS_CURRENT
        ),
        "champion_is_current": True,
        "stale_champion_detected": False,
        "experiment_champion_version": (
            experiment_version
        ),
        "current_champion_version": (
            current_version
        ),
        "champion_parameters_fingerprint": (
            current_fingerprint
        ),
        "promotion_may_continue": True,
        "champion_mutation_performed": False,
        "transaction_executed": False,
        "rollback_executed": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "automatic_rollback_allowed": False,
    }
