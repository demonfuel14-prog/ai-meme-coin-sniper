"""Safe strategy-parameter registry for Phase 3.

The Learning Engine and Challenger system may inspect and test only
parameters explicitly registered here.

Registry values use the same canonical units as the live strategy:
percentage parameters are stored in percentage points. For example,
7.5 means 7.5%, not 0.075.
"""

from __future__ import annotations

import math
from typing import Any


STRATEGY_PARAMETER_REGISTRY_VERSION = (
    "strategy_parameter_registry_v1"
)


class StrategyParameterValidationError(ValueError):
    """Raised when strategy parameters violate the registry."""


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
    },
    "stop_loss_pct": {
        "value_type": "number",
        "default": 7.5,
        "minimum": 2.5,
        "maximum": 25.0,
        "step": 2.5,
        "challenger_testable": True,
    },
    "take_profit_pct": {
        "value_type": "number",
        "default": 20.0,
        "minimum": 5.0,
        "maximum": 50.0,
        "step": 5.0,
        "challenger_testable": True,
    },
}


def get_parameter_registry() -> dict[str, dict[str, Any]]:
    """Return a copy of the strategy-parameter registry."""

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
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
    ):
        raise StrategyParameterValidationError(
            f"{name} must be an integer."
        )

    minimum = definition.get("minimum")
    maximum = definition.get("maximum")
    step = definition.get("step")

    if (
        minimum is not None
        and value < minimum
    ):
        raise StrategyParameterValidationError(
            f"{name} must be at least {minimum}."
        )

    if (
        maximum is not None
        and value > maximum
    ):
        raise StrategyParameterValidationError(
            f"{name} must be at most {maximum}."
        )

    if step is not None:
        anchor = (
            minimum
            if minimum is not None
            else 0
        )

        if (value - anchor) % step != 0:
            raise StrategyParameterValidationError(
                f"{name} must use step {step}."
            )

    return value


def _validate_number_parameter(
    name: str,
    value: Any,
    definition: dict[str, Any],
) -> int | float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
    ):
        raise StrategyParameterValidationError(
            f"{name} must be a finite number."
        )

    numeric_value = float(value)

    if not math.isfinite(numeric_value):
        raise StrategyParameterValidationError(
            f"{name} must be a finite number."
        )

    minimum = definition.get("minimum")
    maximum = definition.get("maximum")
    step = definition.get("step")

    if (
        minimum is not None
        and numeric_value < float(minimum)
    ):
        raise StrategyParameterValidationError(
            f"{name} must be at least {minimum}."
        )

    if (
        maximum is not None
        and numeric_value > float(maximum)
    ):
        raise StrategyParameterValidationError(
            f"{name} must be at most {maximum}."
        )

    if step is not None:
        step_value = float(step)

        if (
            not math.isfinite(step_value)
            or step_value <= 0
        ):
            raise StrategyParameterValidationError(
                f"{name} has an invalid registry step."
            )

        anchor = float(
            minimum
            if minimum is not None
            else 0.0
        )

        steps_from_anchor = (
            numeric_value - anchor
        ) / step_value

        if not math.isclose(
            steps_from_anchor,
            round(steps_from_anchor),
            rel_tol=0.0,
            abs_tol=1e-9,
        ):
            raise StrategyParameterValidationError(
                f"{name} must use step {step}."
            )

    return value


def validate_parameter_value(
    name: str,
    value: Any,
) -> Any:
    """Validate one strategy parameter value."""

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

    if value_type == "number":
        return _validate_number_parameter(
            name,
            value,
            definition,
        )

    raise StrategyParameterValidationError(
        f"{name} has unsupported value type: "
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

    validated: dict[str, Any] = {}

    for name, value in parameters.items():
        validated[name] = (
            validate_parameter_value(
                name,
                value,
            )
        )

    return validated


def get_default_strategy_parameters() -> dict[str, Any]:
    """Return the complete validated default configuration."""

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
    """Safely merge partial proposed changes into a full config."""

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
