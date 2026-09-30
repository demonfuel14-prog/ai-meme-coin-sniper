from dataclasses import dataclass
import math
from typing import Mapping

from python.stress_failure_contract import (
    FAULT_KINDS,
)


@dataclass(frozen=True)
class StressFault:
    kind: str
    severity: float
    probability: float = 1.0

    def __post_init__(self):
        if self.kind not in FAULT_KINDS:
            raise ValueError(
                "unsupported stress fault kind"
            )

        for name, value in (
            ("severity", self.severity),
            ("probability", self.probability),
        ):
            if not math.isfinite(value):
                raise ValueError(
                    f"{name} must be finite"
                )

        if self.severity < 0:
            raise ValueError(
                "severity must be non-negative"
            )

        if not 0 <= self.probability <= 1:
            raise ValueError(
                "probability must be between 0 and 1"
            )


@dataclass(frozen=True)
class StressScenario:
    scenario_id: str
    faults: tuple[StressFault, ...]
    seed: int = 0

    def __post_init__(self):
        if not self.scenario_id.strip():
            raise ValueError(
                "scenario_id must be non-empty"
            )

        if (
            not isinstance(self.seed, int)
            or isinstance(self.seed, bool)
        ):
            raise ValueError(
                "seed must be an integer"
            )

        if not self.faults:
            raise ValueError(
                "scenario requires at least one fault"
            )


@dataclass(frozen=True)
class StressResult:
    scenario_id: str
    passed_invariants: bool
    observations: int
    metrics: Mapping[
        str,
        float | int | bool | str | None,
    ]

    def __post_init__(self):
        if not self.scenario_id.strip():
            raise ValueError(
                "scenario_id must be non-empty"
            )

        if self.observations < 0:
            raise ValueError(
                "observations must be non-negative"
            )
