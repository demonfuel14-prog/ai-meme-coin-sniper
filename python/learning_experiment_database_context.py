"""Read-only Experiment Database context for the Learning Engine.

Phase 6 experiment memory is historical context only. It has no authority
to accept or reject proposals, mutate Champion, promote Challengers,
perform rollback, or execute real-money trades.
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from python.experiment_configuration_memory import (
    has_configuration_been_tested,
    lookup_configuration_fingerprint,
)
from python.experiment_database import (
    EXPERIMENT_DATABASE_PATH,
    ExperimentDatabaseError,
)
from python.experiment_database_fingerprints import (
    build_configuration_fingerprint,
)
from python.negative_experiment_memory import (
    lookup_rejected_configuration_memory,
)


LEARNING_EXPERIMENT_DATABASE_CONTEXT_VERSION = (
    "learning_experiment_database_context_v1"
)

HISTORICAL_MEMORY_READ_ONLY = True
HISTORICAL_MEMORY_CAN_REJECT_PROPOSAL = False
HISTORICAL_MEMORY_CAN_ACCEPT_PROPOSAL = False
HISTORICAL_MEMORY_CAN_MUTATE_CHAMPION = False
HISTORICAL_MEMORY_CAN_PROMOTE_CHAMPION = False
HISTORICAL_MEMORY_CAN_ROLLBACK_CHAMPION = False
HISTORICAL_MEMORY_CAN_EXECUTE_REAL_MONEY = False


def _lookup_identity(
    *,
    parameters: Mapping[str, Any],
    execution_model: Mapping[str, Any] | None,
    database_path: str | Path,
) -> dict[str, Any]:
    normalized_parameters = dict(
        parameters
    )

    normalized_execution_model = (
        None
        if execution_model is None
        else dict(
            execution_model
        )
    )

    configuration_fingerprint = (
        build_configuration_fingerprint(
            parameters=normalized_parameters,
            execution_model=(
                normalized_execution_model
            ),
        )
    )

    try:
        tested_before = (
            has_configuration_been_tested(
                parameters=normalized_parameters,
                execution_model=(
                    normalized_execution_model
                ),
                database_path=database_path,
            )
        )

        historical_configuration = (
            lookup_configuration_fingerprint(
                configuration_fingerprint,
                database_path=database_path,
            )
        )

        negative_history = (
            lookup_rejected_configuration_memory(
                configuration_fingerprint,
                database_path=database_path,
            )
        )

    except ExperimentDatabaseError as error:
        return {
            "status": "UNAVAILABLE",
            "history_available": False,
            "configuration_fingerprint": (
                configuration_fingerprint
            ),
            "tested_before": None,
            "rejected_before": None,
            "historical_configuration": None,
            "negative_history": None,
            "error_type": type(error).__name__,
        }

    rejected_before = (
        negative_history.get(
            "rejected_before"
        )
        is True
    )

    if rejected_before:
        status = "NEGATIVE_HISTORY"

    elif tested_before:
        status = "TESTED_HISTORY"

    else:
        status = "NO_HISTORY"

    return {
        "status": status,
        "history_available": True,
        "configuration_fingerprint": (
            configuration_fingerprint
        ),
        "tested_before": bool(
            tested_before
        ),
        "rejected_before": (
            rejected_before
        ),
        "historical_configuration": (
            deepcopy(
                historical_configuration
            )
        ),
        "negative_history": deepcopy(
            negative_history
        ),
        "error_type": None,
    }


def _lookup_configuration_context(
    *,
    parameters: Mapping[str, Any],
    execution_model: Mapping[str, Any] | None,
    database_path: str | Path,
) -> dict[str, Any]:
    if not isinstance(
        parameters,
        Mapping,
    ):
        raise TypeError(
            "Learning Engine parameters "
            "must be a mapping."
        )

    parameter_snapshot = dict(
        parameters
    )

    parameter_only = (
        _lookup_identity(
            parameters=parameter_snapshot,
            execution_model=None,
            database_path=database_path,
        )
    )

    execution_qualified = None

    if execution_model is not None:
        execution_qualified = (
            _lookup_identity(
                parameters=parameter_snapshot,
                execution_model=(
                    execution_model
                ),
                database_path=database_path,
            )
        )

    identities = {
        "parameter_only": (
            parameter_only
        ),
        "execution_model_qualified": (
            execution_qualified
        ),
    }

    present_identities = [
        identity
        for identity in identities.values()
        if identity is not None
    ]

    unavailable = any(
        identity[
            "history_available"
        ]
        is False
        for identity in present_identities
    )

    if unavailable:
        status = "UNAVAILABLE"
        tested_before = None
        rejected_before = None
        history_available = False

    else:
        tested_before = any(
            identity[
                "tested_before"
            ]
            is True
            for identity in present_identities
        )

        rejected_before = any(
            identity[
                "rejected_before"
            ]
            is True
            for identity in present_identities
        )

        history_available = True

        if rejected_before:
            status = "NEGATIVE_HISTORY"

        elif tested_before:
            status = "TESTED_HISTORY"

        else:
            status = "NO_HISTORY"

    execution_fingerprint = (
        None
        if execution_qualified is None
        else execution_qualified[
            "configuration_fingerprint"
        ]
    )

    return {
        "status": status,
        "history_available": (
            history_available
        ),
        "history_usable_for_decision": False,

        # Parameter-only identity is retained as the
        # primary historical identity because completed
        # immutable experiment records use it.
        "configuration_fingerprint": (
            parameter_only[
                "configuration_fingerprint"
            ]
        ),

        "parameter_only_configuration_fingerprint": (
            parameter_only[
                "configuration_fingerprint"
            ]
        ),

        "execution_model_configuration_fingerprint": (
            execution_fingerprint
        ),

        "tested_before": (
            tested_before
        ),

        "rejected_before": (
            rejected_before
        ),

        "historical_configuration": (
            deepcopy(
                parameter_only[
                    "historical_configuration"
                ]
            )
        ),

        "negative_history": (
            deepcopy(
                parameter_only[
                    "negative_history"
                ]
            )
        ),

        "identities": deepcopy(
            identities
        ),
    }


def build_learning_experiment_database_context(
    *,
    current_parameters: Mapping[str, Any],
    proposed_parameters: Mapping[str, Any] | None = None,
    execution_model: Mapping[str, Any] | None = None,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
) -> dict[str, Any]:
    """Return historical memory without changing Learning Engine decisions."""

    current_context = (
        _lookup_configuration_context(
            parameters=current_parameters,
            execution_model=execution_model,
            database_path=database_path,
        )
    )

    proposed_context = None

    if proposed_parameters is not None:
        proposed_context = (
            _lookup_configuration_context(
                parameters=proposed_parameters,
                execution_model=execution_model,
                database_path=database_path,
            )
        )

    return {
        "context_version": (
            LEARNING_EXPERIMENT_DATABASE_CONTEXT_VERSION
        ),

        "historical_memory_read_only": True,

        "historical_memory_influenced_decision": False,

        "current_configuration": (
            current_context
        ),

        "proposed_configuration": (
            proposed_context
        ),

        "automatic_rejection_allowed": False,
        "automatic_acceptance_allowed": False,
        "champion_mutation_allowed": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "automatic_rollback_allowed": False,
        "real_money_execution_allowed": False,
    }
