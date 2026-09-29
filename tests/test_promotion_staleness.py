from copy import deepcopy

import pytest

from python.champion_config_store import (
    build_champion_config,
)
from python.promotion_staleness import (
    PROMOTION_STALENESS_VERSION,
    STALE_CHAMPION_STATUS_CURRENT,
    StaleChampionError,
    verify_champion_not_stale,
)


CHAMPION_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}

CANDIDATE_PARAMETERS = {
    "score_threshold": 70,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def _champion(
    version="strategy_14",
    parameters=None,
):
    return build_champion_config(
        version,
        (
            CHAMPION_PARAMETERS
            if parameters is None
            else parameters
        ),
    )


def _experiment():
    return {
        "test_id": "test_001",
        "proposal_id": "proposal_001",
        "champion_version": "strategy_14",
        "challenger_version": (
            "strategy_14_candidate"
        ),
        "champion_parameters": dict(
            CHAMPION_PARAMETERS
        ),
        "challenger_parameters": dict(
            CANDIDATE_PARAMETERS
        ),
    }


def _proposal():
    return {
        "proposal_id": "proposal_001",
        "test_id": "test_001",
        "champion_version": "strategy_14",
        "proposed_challenger_version": (
            "strategy_14_candidate"
        ),
        "current_parameters": dict(
            CHAMPION_PARAMETERS
        ),
        "proposed_parameters": {
            "score_threshold": 70,
        },
    }


def _request():
    champion = _champion()

    return {
        "request_id": (
            "promotion_request_test_001"
        ),
        "test_id": "test_001",
        "proposal_id": "proposal_001",
        "from_champion_version": (
            "strategy_14"
        ),
        "candidate_version": (
            "strategy_14_candidate"
        ),
        "from_parameters": dict(
            CHAMPION_PARAMETERS
        ),
        "candidate_parameters": dict(
            CANDIDATE_PARAMETERS
        ),
        "from_parameters_fingerprint": (
            champion[
                "parameters_fingerprint"
            ]
        ),
    }


def _run(
    *,
    experiment=None,
    proposal=None,
    request=None,
    champion=None,
):
    return verify_champion_not_stale(
        experiment_result=(
            _experiment()
            if experiment is None
            else experiment
        ),
        proposal=(
            _proposal()
            if proposal is None
            else proposal
        ),
        promotion_request=(
            _request()
            if request is None
            else request
        ),
        champion_config=(
            _champion()
            if champion is None
            else champion
        ),
    )


def test_staleness_version_is_frozen():
    assert (
        PROMOTION_STALENESS_VERSION
        == "promotion_staleness_v1"
    )


def test_current_champion_passes():
    result = _run()

    assert (
        result["status"]
        == STALE_CHAMPION_STATUS_CURRENT
    )

    assert result["champion_is_current"] is True

    assert (
        result["stale_champion_detected"]
        is False
    )

    assert (
        result["promotion_may_continue"]
        is True
    )

    assert (
        result[
            "experiment_champion_version"
        ]
        == "strategy_14"
    )

    assert (
        result["current_champion_version"]
        == "strategy_14"
    )


def test_changed_champion_version_is_stale():
    champion = _champion(
        version="strategy_15",
    )

    with pytest.raises(
        StaleChampionError,
        match="Stale Champion detected",
    ):
        _run(
            champion=champion
        )


def test_same_version_changed_parameters_is_stale():
    changed_parameters = dict(
        CHAMPION_PARAMETERS
    )

    changed_parameters[
        "score_threshold"
    ] = 70

    champion = _champion(
        version="strategy_14",
        parameters=changed_parameters,
    )

    with pytest.raises(
        StaleChampionError,
        match="Stale Champion detected",
    ):
        _run(
            champion=champion
        )


def test_experiment_baseline_version_must_match():
    experiment = _experiment()

    experiment["champion_version"] = (
        "strategy_13"
    )

    with pytest.raises(
        StaleChampionError
    ):
        _run(
            experiment=experiment
        )


def test_proposal_baseline_version_must_match():
    proposal = _proposal()

    proposal["champion_version"] = (
        "strategy_13"
    )

    with pytest.raises(
        StaleChampionError
    ):
        _run(
            proposal=proposal
        )


def test_request_baseline_version_must_match():
    request = _request()

    request["from_champion_version"] = (
        "strategy_13"
    )

    with pytest.raises(
        StaleChampionError
    ):
        _run(
            request=request
        )


def test_experiment_baseline_parameters_must_match():
    experiment = _experiment()

    experiment["champion_parameters"][
        "score_threshold"
    ] = 60

    with pytest.raises(
        StaleChampionError
    ):
        _run(
            experiment=experiment
        )


def test_proposal_baseline_parameters_must_match():
    proposal = _proposal()

    proposal["current_parameters"][
        "score_threshold"
    ] = 60

    with pytest.raises(
        StaleChampionError
    ):
        _run(
            proposal=proposal
        )


def test_request_baseline_parameters_must_match():
    request = _request()

    request["from_parameters"][
        "score_threshold"
    ] = 60

    with pytest.raises(
        StaleChampionError
    ):
        _run(
            request=request
        )


def test_request_fingerprint_must_match_current():
    request = _request()

    request[
        "from_parameters_fingerprint"
    ] = "0" * 64

    with pytest.raises(
        StaleChampionError
    ):
        _run(
            request=request
        )


def test_invalid_canonical_fingerprint_fails_closed():
    champion = _champion()

    champion[
        "parameters_fingerprint"
    ] = "0" * 64

    with pytest.raises(
        StaleChampionError
    ):
        _run(
            champion=champion
        )


def test_missing_experiment_baseline_fails_closed():
    experiment = _experiment()

    experiment.pop(
        "champion_version"
    )

    with pytest.raises(
        StaleChampionError
    ):
        _run(
            experiment=experiment
        )


def test_default_path_loads_canonical_store(
    monkeypatch,
):
    canonical = _champion()

    monkeypatch.setattr(
        "python.promotion_staleness."
        "load_champion_config",
        lambda: canonical,
    )

    result = verify_champion_not_stale(
        experiment_result=_experiment(),
        proposal=_proposal(),
        promotion_request=_request(),
    )

    assert result["champion_is_current"] is True


def test_guard_performs_no_mutation():
    experiment = _experiment()
    proposal = _proposal()
    request = _request()
    champion = _champion()

    experiment_before = deepcopy(
        experiment
    )

    proposal_before = deepcopy(
        proposal
    )

    request_before = deepcopy(
        request
    )

    champion_before = deepcopy(
        champion
    )

    result = verify_champion_not_stale(
        experiment_result=experiment,
        proposal=proposal,
        promotion_request=request,
        champion_config=champion,
    )

    assert experiment == experiment_before
    assert proposal == proposal_before
    assert request == request_before
    assert champion == champion_before

    assert (
        result[
            "champion_mutation_performed"
        ]
        is False
    )

    assert (
        result["transaction_executed"]
        is False
    )

    assert (
        result["rollback_executed"]
        is False
    )


@pytest.mark.parametrize(
    "field",
    [
        (
            "automatic_champion_"
            "promotion_allowed"
        ),
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
    ],
)
def test_guard_keeps_unsafe_permissions_false(
    field,
):
    result = _run()

    assert result[field] is False
