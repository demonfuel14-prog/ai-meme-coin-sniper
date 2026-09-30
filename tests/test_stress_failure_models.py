import pytest

from python.stress_failure_models import (
    StressFault,
    StressScenario,
)


def test_models_validate_faults_and_scenario():
    fault = StressFault(
        "execution_failure",
        1.0,
        0.5,
    )

    scenario = StressScenario(
        "scenario_1",
        (fault,),
        7,
    )

    assert scenario.seed == 7

    with pytest.raises(ValueError):
        StressFault(
            "unsupported",
            1.0,
        )
