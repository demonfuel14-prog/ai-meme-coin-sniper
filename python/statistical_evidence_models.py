from dataclasses import dataclass
from typing import Any, Mapping


STATISTICAL_EVIDENCE_MODELS_VERSION = (
    "statistical_evidence_models_v1"
)


@dataclass(frozen=True)
class SampleQualityReport:
    total_observations: int
    valid_observations: int
    invalid_observations: int
    minimum_required: int
    sufficient: bool


@dataclass(frozen=True)
class DescriptiveStatistics:
    count: int
    mean: float
    median: float
    sample_stddev: float
    minimum: float
    maximum: float


@dataclass(frozen=True)
class ConfidenceInterval:
    estimate: float
    lower: float
    upper: float
    confidence_level: float
    iterations: int
    seed: int


@dataclass(frozen=True)
class StatisticalComparison:
    sample_size: int
    mean_difference: float
    median_difference: float
    standardized_mean_difference: float | None
    confidence_interval: ConfidenceInterval


@dataclass(frozen=True)
class StatisticalEvidenceRecord:
    evidence_id: str
    category: str
    metrics: Mapping[str, Any]
