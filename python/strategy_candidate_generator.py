"""Safe candidate-strategy generation for Phase 3.

Candidates are generated only from parameters registered as
Challenger-testable in the strategy-parameter registry.

This module does not evaluate candidates, persist proposals,
modify the Champion, or promote strategies.
"""

from __future__ import annotations

from typing import Any

from python.strategy_parameter_registry import (
    get_parameter_registry,
    merge_strategy_parameters,
    validate_strategy_parameters,
)


STRATEGY_CANDIDATE_GENERATOR_VERSION = (
    "strategy_candidate_generator_v1"
)


def _build_candidate(
    current_parameters: dict[str, Any],
    parameter_name: str,
    proposed_value: Any,
    direction: str,
) -> dict[str, Any]:
    changes = {
        parameter_name: proposed_value,
    }

    parameters = merge_strategy_parameters(
        current_parameters,
        changes,
    )

    return {
        "candidate_id": (
            f"{parameter_name}_{proposed_value}"
        ),
        "changed_parameter": parameter_name,
        "direction": direction,
        "previous_value": current_parameters[
            parameter_name
        ],
        "proposed_value": proposed_value,
        "changes": changes,
        "parameters": parameters,
    }


def _candidate_values(
    current_value: Any,
    definition: dict[str, Any],
) -> tuple[Any, Any]:
    value_type = definition.get(
        "value_type"
    )
    step = definition.get("step")

    if value_type == "integer":
        if (
            not isinstance(step, int)
            or isinstance(step, bool)
            or step <= 0
        ):
            raise ValueError(
                "Integer parameter has an "
                "invalid registry step."
            )

        return (
            current_value - step,
            current_value + step,
        )

    if value_type == "number":
        if (
            isinstance(step, bool)
            or not isinstance(
                step,
                (int, float),
            )
            or step <= 0
        ):
            raise ValueError(
                "Numeric parameter has an "
                "invalid registry step."
            )

        return (
            float(current_value) - float(step),
            float(current_value) + float(step),
        )

    raise ValueError(
        "Unsupported Challenger-testable "
        f"parameter type: {value_type}"
    )


def generate_strategy_candidates(
    current_parameters: dict[str, Any],
) -> list[dict[str, Any]]:
    """Generate safe one-step Challenger candidates.

    Each candidate changes exactly one registered,
    Challenger-testable parameter by one registry step.

    Candidates outside registry bounds are omitted.
    The current configuration itself is never returned.
    """

    current = validate_strategy_parameters(
        current_parameters,
        require_all=True,
    )

    registry = get_parameter_registry()

    candidates: list[dict[str, Any]] = []

    for name in sorted(registry):
        definition = registry[name]

        if (
            definition.get(
                "challenger_testable"
            )
            is not True
        ):
            continue

        current_value = current[name]

        (
            lower_value,
            upper_value,
        ) = _candidate_values(
            current_value,
            definition,
        )

        minimum = definition.get("minimum")
        maximum = definition.get("maximum")

        if (
            minimum is None
            or lower_value >= minimum
        ):
            candidates.append(
                _build_candidate(
                    current,
                    name,
                    lower_value,
                    "decrease",
                )
            )

        if (
            maximum is None
            or upper_value <= maximum
        ):
            candidates.append(
                _build_candidate(
                    current,
                    name,
                    upper_value,
                    "increase",
                )
            )

    return candidates
