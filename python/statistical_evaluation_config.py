from dataclasses import dataclass


STATISTICAL_EVALUATION_CONFIG_VERSION = (
    "statistical_evaluation_config_v1"
)


@dataclass(frozen=True)
class StatisticalEvaluationConfig:
    minimum_sample_size: int = 30
    bootstrap_iterations: int = 2000
    confidence_level: float = 0.95
    bootstrap_seed: int = 14001
    multiple_comparison_alpha: float = 0.05
    trim_fraction: float = 0.10

    def __post_init__(self):
        if (
            not isinstance(self.minimum_sample_size, int)
            or isinstance(self.minimum_sample_size, bool)
            or self.minimum_sample_size < 2
        ):
            raise ValueError(
                "minimum_sample_size must be an integer >= 2"
            )

        if (
            not isinstance(self.bootstrap_iterations, int)
            or isinstance(self.bootstrap_iterations, bool)
            or self.bootstrap_iterations < 100
        ):
            raise ValueError(
                "bootstrap_iterations must be >= 100"
            )

        if not 0.0 < self.confidence_level < 1.0:
            raise ValueError(
                "confidence_level must be between 0 and 1"
            )

        if not 0.0 < self.multiple_comparison_alpha < 1.0:
            raise ValueError(
                "multiple_comparison_alpha must be between 0 and 1"
            )

        if not 0.0 <= self.trim_fraction < 0.5:
            raise ValueError(
                "trim_fraction must be in [0, 0.5)"
            )
