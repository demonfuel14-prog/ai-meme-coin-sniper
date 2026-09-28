import pytest

from python.strategy_candidate_generator import (
    STRATEGY_CANDIDATE_GENERATOR_VERSION,
    generate_strategy_candidates,
)
from python.strategy_parameter_registry import (
    StrategyParameterValidationError,
    validate_strategy_parameters,
)


def test_generator_version():
    assert (
        STRATEGY_CANDIDATE_GENERATOR_VERSION
        == "strategy_candidate_generator_v1"
    )


def test_generates_adjacent_candidates_from_default():
    current = {
        "score_threshold": 65,
    }

    candidates = generate_strategy_candidates(
        current
    )

    assert len(candidates) == 2

    assert candidates[0] == {
        "candidate_id": "score_threshold_60",
        "changed_parameter": "score_threshold",
        "direction": "decrease",
        "previous_value": 65,
        "proposed_value": 60,
        "changes": {
            "score_threshold": 60,
        },
        "parameters": {
            "score_threshold": 60,
        },
    }

    assert candidates[1] == {
        "candidate_id": "score_threshold_70",
        "changed_parameter": "score_threshold",
        "direction": "increase",
        "previous_value": 65,
        "proposed_value": 70,
        "changes": {
            "score_threshold": 70,
        },
        "parameters": {
            "score_threshold": 70,
        },
    }


def test_lower_boundary_only_generates_increase():
    candidates = generate_strategy_candidates(
        {
            "score_threshold": 5,
        }
    )

    assert len(candidates) == 1

    assert candidates[0][
        "candidate_id"
    ] == "score_threshold_10"

    assert candidates[0][
        "direction"
    ] == "increase"

    assert candidates[0][
        "parameters"
    ] == {
        "score_threshold": 10,
    }


def test_upper_boundary_only_generates_decrease():
    candidates = generate_strategy_candidates(
        {
            "score_threshold": 80,
        }
    )

    assert len(candidates) == 1

    assert candidates[0][
        "candidate_id"
    ] == "score_threshold_75"

    assert candidates[0][
        "direction"
    ] == "decrease"

    assert candidates[0][
        "parameters"
    ] == {
        "score_threshold": 75,
    }


@pytest.mark.parametrize(
    "parameters",
    [
        {},
        {
            "score_threshold": 0,
        },
        {
            "score_threshold": 66,
        },
        {
            "score_threshold": 85,
        },
        {
            "score_threshold": True,
        },
        {
            "score_threshold": 65.0,
        },
        {
            "score_threshold": "65",
        },
        {
            "score_threshold": 65,
            "unknown_parameter": 10,
        },
    ],
)
def test_invalid_current_configuration_is_rejected(
    parameters,
):
    with pytest.raises(
        StrategyParameterValidationError
    ):
        generate_strategy_candidates(
            parameters
        )


def test_generator_does_not_mutate_current_parameters():
    current = {
        "score_threshold": 65,
    }

    original = dict(current)

    generate_strategy_candidates(
        current
    )

    assert current == original


def test_generator_is_deterministic():
    current = {
        "score_threshold": 65,
    }

    first = generate_strategy_candidates(
        current
    )

    second = generate_strategy_candidates(
        current
    )

    assert first == second


def test_every_candidate_is_registry_valid():
    candidates = generate_strategy_candidates(
        {
            "score_threshold": 65,
        }
    )

    for candidate in candidates:
        validated = validate_strategy_parameters(
            candidate["parameters"],
            require_all=True,
        )

        assert (
            validated
            == candidate["parameters"]
        )


def test_each_candidate_changes_exactly_one_parameter():
    current = {
        "score_threshold": 65,
    }

    candidates = generate_strategy_candidates(
        current
    )

    for candidate in candidates:
        changed = {
            name
            for name, value
            in candidate["parameters"].items()
            if current[name] != value
        }

        assert len(changed) == 1

        assert changed == {
            candidate["changed_parameter"]
        }

        assert candidate["changes"] == {
            candidate["changed_parameter"]:
                candidate["proposed_value"],
        }

        assert (
            candidate["previous_value"]
            == current[
                candidate[
                    "changed_parameter"
                ]
            ]
        )


def test_generator_never_returns_current_configuration():
    current = {
        "score_threshold": 65,
    }

    candidates = generate_strategy_candidates(
        current
    )

    assert all(
        candidate["parameters"]
        != current
        for candidate in candidates
    )
