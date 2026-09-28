import pytest

from python.strategy_candidate_generator import (
    generate_strategy_candidates,
)
from python.strategy_parameter_registry import (
    StrategyParameterValidationError,
    get_default_strategy_parameters,
    get_parameter_definition,
    get_parameter_registry,
    merge_strategy_parameters,
    validate_parameter_value,
    validate_strategy_parameters,
)


EXPECTED_DEFAULTS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def test_registry_contains_three_strategy_parameters():
    registry = get_parameter_registry()

    assert set(registry) == {
        "score_threshold",
        "stop_loss_pct",
        "take_profit_pct",
    }


def test_multi_parameter_defaults():
    assert (
        get_default_strategy_parameters()
        == EXPECTED_DEFAULTS
    )


def test_stop_loss_definition():
    definition = get_parameter_definition(
        "stop_loss_pct"
    )

    assert definition == {
        "value_type": "number",
        "default": 7.5,
        "minimum": 2.5,
        "maximum": 25.0,
        "step": 2.5,
        "challenger_testable": True,
    }


def test_take_profit_definition():
    definition = get_parameter_definition(
        "take_profit_pct"
    )

    assert definition == {
        "value_type": "number",
        "default": 20.0,
        "minimum": 5.0,
        "maximum": 50.0,
        "step": 5.0,
        "challenger_testable": True,
    }


@pytest.mark.parametrize(
    "value",
    [
        2.5,
        5.0,
        7.5,
        10.0,
        25.0,
    ],
)
def test_valid_stop_loss_values(value):
    assert (
        validate_parameter_value(
            "stop_loss_pct",
            value,
        )
        == value
    )


@pytest.mark.parametrize(
    "value",
    [
        0.0,
        2.0,
        3.0,
        27.5,
        True,
        False,
        "7.5",
        None,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_stop_loss_values(value):
    with pytest.raises(
        StrategyParameterValidationError
    ):
        validate_parameter_value(
            "stop_loss_pct",
            value,
        )


@pytest.mark.parametrize(
    "value",
    [
        5.0,
        10.0,
        20.0,
        25.0,
        50.0,
    ],
)
def test_valid_take_profit_values(value):
    assert (
        validate_parameter_value(
            "take_profit_pct",
            value,
        )
        == value
    )


@pytest.mark.parametrize(
    "value",
    [
        0.0,
        4.0,
        7.5,
        52.5,
        True,
        False,
        "20",
        None,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_take_profit_values(value):
    with pytest.raises(
        StrategyParameterValidationError
    ):
        validate_parameter_value(
            "take_profit_pct",
            value,
        )


def test_complete_multi_parameter_configuration():
    parameters = {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }

    assert (
        validate_strategy_parameters(
            parameters,
            require_all=True,
        )
        == parameters
    )


def test_complete_configuration_requires_exit_parameters():
    with pytest.raises(
        StrategyParameterValidationError
    ):
        validate_strategy_parameters(
            {
                "score_threshold": 65,
            },
            require_all=True,
        )


def test_merge_stop_loss_change():
    merged = merge_strategy_parameters(
        EXPECTED_DEFAULTS,
        {
            "stop_loss_pct": 10.0,
        },
    )

    assert merged == {
        "score_threshold": 65,
        "stop_loss_pct": 10.0,
        "take_profit_pct": 20.0,
    }


def test_merge_take_profit_change():
    merged = merge_strategy_parameters(
        EXPECTED_DEFAULTS,
        {
            "take_profit_pct": 25.0,
        },
    )

    assert merged == {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 25.0,
    }


def test_generator_creates_six_one_step_candidates():
    candidates = generate_strategy_candidates(
        EXPECTED_DEFAULTS
    )

    actual = {
        (
            candidate["changed_parameter"],
            candidate["proposed_value"],
            candidate["direction"],
        )
        for candidate in candidates
    }

    assert actual == {
        (
            "score_threshold",
            60,
            "decrease",
        ),
        (
            "score_threshold",
            70,
            "increase",
        ),
        (
            "stop_loss_pct",
            5.0,
            "decrease",
        ),
        (
            "stop_loss_pct",
            10.0,
            "increase",
        ),
        (
            "take_profit_pct",
            15.0,
            "decrease",
        ),
        (
            "take_profit_pct",
            25.0,
            "increase",
        ),
    }

    assert len(candidates) == 6


def test_every_multi_parameter_candidate_is_valid():
    candidates = generate_strategy_candidates(
        EXPECTED_DEFAULTS
    )

    for candidate in candidates:
        assert (
            validate_strategy_parameters(
                candidate["parameters"],
                require_all=True,
            )
            == candidate["parameters"]
        )


def test_each_candidate_changes_only_one_parameter():
    candidates = generate_strategy_candidates(
        EXPECTED_DEFAULTS
    )

    for candidate in candidates:
        changed = {
            name
            for name, value
            in candidate["parameters"].items()
            if EXPECTED_DEFAULTS[name] != value
        }

        assert changed == {
            candidate["changed_parameter"]
        }
