import json

import pytest

from python import strategy_proposals
from python.strategy_parameter_registry import (
    STRATEGY_PARAMETER_REGISTRY_VERSION,
    StrategyParameterValidationError,
    get_default_strategy_parameters,
    get_parameter_definition,
    get_parameter_registry,
    merge_strategy_parameters,
    validate_parameter_value,
    validate_strategy_parameters,
)


DEFAULT_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def test_registry_version_and_default():
    assert (
        STRATEGY_PARAMETER_REGISTRY_VERSION
        == "strategy_parameter_registry_v1"
    )

    registry = get_parameter_registry()

    assert set(registry) == {
        "score_threshold",
        "stop_loss_pct",
        "take_profit_pct",
    }

    definition = registry[
        "score_threshold"
    ]

    assert definition["value_type"] == "integer"
    assert definition["default"] == 65
    assert definition["minimum"] == 5
    assert definition["maximum"] == 80
    assert definition["step"] == 5
    assert (
        definition["challenger_testable"]
        is True
    )

    assert (
        get_default_strategy_parameters()
        == DEFAULT_PARAMETERS
    )


def test_registry_returns_copies():
    registry = get_parameter_registry()

    registry[
        "score_threshold"
    ]["default"] = 999

    fresh = get_parameter_registry()

    assert (
        fresh["score_threshold"]["default"]
        == 65
    )

    definition = get_parameter_definition(
        "score_threshold"
    )

    definition["maximum"] = 999

    fresh_definition = (
        get_parameter_definition(
            "score_threshold"
        )
    )

    assert (
        fresh_definition["maximum"]
        == 80
    )


@pytest.mark.parametrize(
    "value",
    [
        5,
        10,
        65,
        75,
        80,
    ],
)
def test_score_threshold_accepts_safe_values(
    value,
):
    assert (
        validate_parameter_value(
            "score_threshold",
            value,
        )
        == value
    )


@pytest.mark.parametrize(
    "value",
    [
        0,
        4,
        85,
        100,
        6,
        66,
        True,
        False,
        65.0,
        "65",
        None,
    ],
)
def test_score_threshold_rejects_unsafe_values(
    value,
):
    with pytest.raises(
        StrategyParameterValidationError
    ):
        validate_parameter_value(
            "score_threshold",
            value,
        )


def test_unknown_parameter_is_rejected():
    with pytest.raises(
        StrategyParameterValidationError,
        match="Unknown strategy parameter",
    ):
        validate_parameter_value(
            "not_a_real_parameter",
            10,
        )

    with pytest.raises(
        StrategyParameterValidationError,
        match="Unknown strategy parameter",
    ):
        validate_strategy_parameters(
            {
                **DEFAULT_PARAMETERS,
                "not_a_real_parameter": 10,
            }
        )


def test_complete_configuration_is_required_when_requested():
    with pytest.raises(
        StrategyParameterValidationError,
        match="Missing required",
    ):
        validate_strategy_parameters(
            {},
            require_all=True,
        )

    assert (
        validate_strategy_parameters(
            DEFAULT_PARAMETERS,
            require_all=True,
        )
        == DEFAULT_PARAMETERS
    )


def test_partial_configuration_allowed_for_changes():
    assert (
        validate_strategy_parameters(
            {},
            require_all=False,
        )
        == {}
    )

    assert (
        validate_strategy_parameters(
            {
                "score_threshold": 75,
            },
            require_all=False,
        )
        == {
            "score_threshold": 75,
        }
    )


def test_non_dictionary_configuration_is_rejected():
    with pytest.raises(
        StrategyParameterValidationError,
        match="must be a dictionary",
    ):
        validate_strategy_parameters(
            ["score_threshold", 65]
        )


def test_merge_applies_valid_change():
    current = dict(DEFAULT_PARAMETERS)

    changes = {
        "score_threshold": 75,
    }

    result = merge_strategy_parameters(
        current,
        changes,
    )

    assert result == {
        "score_threshold": 75,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }

    assert current == DEFAULT_PARAMETERS

    assert changes == {
        "score_threshold": 75,
    }


def test_merge_rejects_invalid_change():
    with pytest.raises(
        StrategyParameterValidationError
    ):
        merge_strategy_parameters(
            DEFAULT_PARAMETERS,
            {
                "score_threshold": 66,
            },
        )


def test_merge_requires_valid_current_configuration():
    with pytest.raises(
        StrategyParameterValidationError
    ):
        merge_strategy_parameters(
            {},
            {
                "score_threshold": 75,
            },
        )


def _proposal_for_registry_test(
    current_parameters,
    proposed_parameters,
):
    return {
        "proposal_id": "proposal_registry_test",
        "created_at": "2026-09-28T00:00:00+00:00",
        "status": "PROPOSED",
        "champion_version": "strategy_14",
        "proposed_challenger_version": (
            "strategy_14_candidate"
        ),
        "current_parameters": current_parameters,
        "proposed_parameters": proposed_parameters,
        "reasons": [
            "Registry integration test."
        ],
        "evidence": {},
        "automatic_promotion_allowed": False,
    }


def test_save_proposal_accepts_valid_registered_parameters(
    tmp_path,
    monkeypatch,
):
    history_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    monkeypatch.setattr(
        strategy_proposals,
        "PROPOSAL_HISTORY_PATH",
        history_path,
    )

    proposal = _proposal_for_registry_test(
        dict(DEFAULT_PARAMETERS),
        {
            "score_threshold": 75,
        },
    )

    assert (
        strategy_proposals.save_proposal(
            proposal
        )
        is True
    )

    assert history_path.exists()

    history = json.loads(
        history_path.read_text(
            encoding="utf-8"
        )
    )

    assert len(history) == 1

    assert (
        history[0]["current_parameters"]
        == DEFAULT_PARAMETERS
    )

    assert (
        history[0]["proposed_parameters"]
        == {
            "score_threshold": 75,
        }
    )


def test_save_proposal_rejects_unsafe_value_before_write(
    tmp_path,
    monkeypatch,
):
    history_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    monkeypatch.setattr(
        strategy_proposals,
        "PROPOSAL_HISTORY_PATH",
        history_path,
    )

    proposal = _proposal_for_registry_test(
        dict(DEFAULT_PARAMETERS),
        {
            "score_threshold": 85,
        },
    )

    with pytest.raises(
        StrategyParameterValidationError
    ):
        strategy_proposals.save_proposal(
            proposal
        )

    assert not history_path.exists()


def test_save_proposal_rejects_unknown_parameter_before_write(
    tmp_path,
    monkeypatch,
):
    history_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    monkeypatch.setattr(
        strategy_proposals,
        "PROPOSAL_HISTORY_PATH",
        history_path,
    )

    proposal = _proposal_for_registry_test(
        dict(DEFAULT_PARAMETERS),
        {
            "not_a_real_parameter": 10,
        },
    )

    with pytest.raises(
        StrategyParameterValidationError,
        match="Unknown strategy parameter",
    ):
        strategy_proposals.save_proposal(
            proposal
        )

    assert not history_path.exists()


def test_save_proposal_rejects_incomplete_current_parameters_before_write(
    tmp_path,
    monkeypatch,
):
    history_path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    monkeypatch.setattr(
        strategy_proposals,
        "PROPOSAL_HISTORY_PATH",
        history_path,
    )

    proposal = _proposal_for_registry_test(
        {},
        {
            "score_threshold": 75,
        },
    )

    with pytest.raises(
        StrategyParameterValidationError,
        match="Missing required",
    ):
        strategy_proposals.save_proposal(
            proposal
        )

    assert not history_path.exists()
