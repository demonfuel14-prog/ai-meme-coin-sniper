import pytest

from python.strategy_candidate_generator import (
    STRATEGY_CANDIDATE_GENERATOR_VERSION,
    generate_strategy_candidates,
)
from python.strategy_parameter_registry import (
    StrategyParameterValidationError,
    validate_strategy_parameters,
)


DEFAULT_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def _score_candidates(candidates):
    return [
        candidate
        for candidate in candidates
        if candidate["changed_parameter"]
        == "score_threshold"
    ]


def test_generator_version():
    assert (
        STRATEGY_CANDIDATE_GENERATOR_VERSION
        == "strategy_candidate_generator_v1"
    )


def test_generates_adjacent_candidates_from_default():
    current = dict(DEFAULT_PARAMETERS)

    candidates = _score_candidates(
        generate_strategy_candidates(
            current
        )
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
            "stop_loss_pct": 7.5,
            "take_profit_pct": 20.0,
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
            "stop_loss_pct": 7.5,
            "take_profit_pct": 20.0,
        },
    }


def test_lower_boundary_only_generates_increase():
    current = {
        **DEFAULT_PARAMETERS,
        "score_threshold": 5,
    }

    candidates = _score_candidates(
        generate_strategy_candidates(
            current
        )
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
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }


def test_upper_boundary_only_generates_decrease():
    current = {
        **DEFAULT_PARAMETERS,
        "score_threshold": 80,
    }

    candidates = _score_candidates(
        generate_strategy_candidates(
            current
        )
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
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }


@pytest.mark.parametrize(
    "parameters",
    [
        {},
        {
            **DEFAULT_PARAMETERS,
            "score_threshold": 0,
        },
        {
            **DEFAULT_PARAMETERS,
            "score_threshold": 66,
        },
        {
            **DEFAULT_PARAMETERS,
            "score_threshold": 85,
        },
        {
            **DEFAULT_PARAMETERS,
            "score_threshold": True,
        },
        {
            **DEFAULT_PARAMETERS,
            "score_threshold": 65.0,
        },
        {
            **DEFAULT_PARAMETERS,
            "score_threshold": "65",
        },
        {
            **DEFAULT_PARAMETERS,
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
    current = dict(DEFAULT_PARAMETERS)
    original = dict(current)

    generate_strategy_candidates(
        current
    )

    assert current == original


def test_generator_is_deterministic():
    current = dict(DEFAULT_PARAMETERS)

    first = generate_strategy_candidates(
        current
    )

    second = generate_strategy_candidates(
        current
    )

    assert first == second


def test_every_candidate_is_registry_valid():
    candidates = generate_strategy_candidates(
        DEFAULT_PARAMETERS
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
    current = dict(DEFAULT_PARAMETERS)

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
    current = dict(DEFAULT_PARAMETERS)

    candidates = generate_strategy_candidates(
        current
    )

    assert all(
        candidate["parameters"]
        != current
        for candidate in candidates
    )
