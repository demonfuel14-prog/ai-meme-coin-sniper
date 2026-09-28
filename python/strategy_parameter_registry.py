"""Strategy-parameter registry for Phase 3 safe testing.

This module defines the parameters that the Learning Engine is
currently allowed to propose for Challenger testing.

The registry is intentionally conservative. A parameter should not
be added here until the Challenger pipeline can actually test it
safely and consistently.

Validation rejects unsafe or unsupported values. It does not clamp
or silently repair proposals.
"""

from __future__ import annotations

from typing import Any


STRATEGY_PARAMETER_REGISTRY_VERSION = (
    "strategy_parameter_registry_v1"
)


class StrategyParameterValidationError(
    ValueError
):
    """Raised when strategy parameters fail registry validation."""


STRATEGY_PARAMETER_REGISTRY: dict[
    str,
    dict[str, Any],
] = {
    "score_threshold": {
        "value_type": "integer",
        "default": 65,
        "minimum": 5,
        "maximum": 80,
        "step": 5,
        "challenger_testable": True,
        "description": (
            "Minimum scanner score required for "
            "a token to qualify for entry."
        ),
    },
}


def get_parameter_registry() -> dict[
    str,
    dict[str, Any],
]:
    """Return a copy of the registered parameter definitions."""

    return {
        name: dict(definition)
        for name, definition
        in STRATEGY_PARAMETER_REGISTRY.items()
    }


def get_parameter_definition(
    name: str,
) -> dict[str, Any]:
    """Return one registered parameter definition."""

    definition = STRATEGY_PARAMETER_REGISTRY.get(
        name
    )

    if definition is None:
        raise StrategyParameterValidationError(
            f"Unknown strategy parameter: {name}"
        )

    return dict(definition)


def _validate_integer_parameter(
    name: str,
    value: Any,
    definition: dict[str, Any],
) -> int:
    if isinstance(value, bool) or not isinstance(
        value,
        int,
    ):
        raise StrategyParameterValidationError(
            f"{name} must be an integer."
        )

    minimum = definition.get("minimum")
    maximum = definition.get("maximum")
    step = definition.get("step")

    if minimum is not None and value < minimum:
        raise StrategyParameterValidationError(
            f"{name} must be at least {minimum}."
        )

    if maximum is not None and value > maximum:
        raise StrategyParameterValidationError(
            f"{name} must be at most {maximum}."
        )

    if (
        step is not None
        and minimum is not None
        and (value - minimum) % step != 0
    ):
        raise StrategyParameterValidationError(
            f"{name} must use increments of {step} "
            f"starting at {minimum}."
        )

    return value


def validate_parameter_value(
    name: str,
    value: Any,
) -> Any:
    """Validate and return one parameter value."""

    definition = get_parameter_definition(
        name
    )

    value_type = definition.get(
        "value_type"
    )

    if value_type == "integer":
        return _validate_integer_parameter(
            name,
            value,
            definition,
        )

    raise StrategyParameterValidationError(
        f"{name} has unsupported registry type: "
        f"{value_type}"
    )


def validate_strategy_parameters(
    parameters: dict[str, Any],
    *,
    require_all: bool = False,
) -> dict[str, Any]:
    """Validate a strategy parameter dictionary.

    Unknown parameters are rejected. When require_all is True,
    every registered Challenger-testable parameter must be present.
    """

    if not isinstance(parameters, dict):
        raise StrategyParameterValidationError(
            "Strategy parameters must be a dictionary."
        )

    unknown = sorted(
        set(parameters)
        - set(STRATEGY_PARAMETER_REGISTRY)
    )

    if unknown:
        raise StrategyParameterValidationError(
            "Unknown strategy parameter(s): "
            + ", ".join(unknown)
        )

    if require_all:
        required = {
            name
            for name, definition
            in STRATEGY_PARAMETER_REGISTRY.items()
            if definition.get(
                "challenger_testable"
            )
            is True
        }

        missing = sorted(
            required - set(parameters)
        )

        if missing:
            raise StrategyParameterValidationError(
                "Missing required strategy "
                "parameter(s): "
                + ", ".join(missing)
            )

    return {
        name: validate_parameter_value(
            name,
            value,
        )
        for name, value in parameters.items()
    }


def get_default_strategy_parameters() -> dict[
    str,
    Any,
]:
    """Return validated defaults for testable parameters."""

    defaults = {
        name: definition["default"]
        for name, definition
        in STRATEGY_PARAMETER_REGISTRY.items()
        if definition.get(
            "challenger_testable"
        )
        is True
    }

    return validate_strategy_parameters(
        defaults,
        require_all=True,
    )


def merge_strategy_parameters(
    current_parameters: dict[str, Any],
    proposed_changes: dict[str, Any],
) -> dict[str, Any]:
    """Apply proposed changes and validate the complete result."""

    current = validate_strategy_parameters(
        current_parameters,
        require_all=True,
    )

    changes = validate_strategy_parameters(
        proposed_changes,
        require_all=False,
    )

    merged = dict(current)
    merged.update(changes)

    return validate_strategy_parameters(
        merged,
        require_all=True,
    )
