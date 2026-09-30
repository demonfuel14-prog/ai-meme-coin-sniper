from dataclasses import FrozenInstanceError

import pytest

from python.statistical_evidence_models import (
    SampleQualityReport,
)


def test_models_are_immutable():
    report = SampleQualityReport(
        total_observations=100,
        valid_observations=100,
        invalid_observations=0,
        minimum_required=30,
        sufficient=True,
    )

    with pytest.raises(FrozenInstanceError):
        report.sufficient = False
