from dataclasses import dataclass
from itertools import product
from typing import Any
from typing import Callable
from typing import Mapping


STRESS_MATRIX_RUNNER_VERSION = (
    "stress_matrix_runner_v1"
)


@dataclass(frozen=True)
class StressMatrixCase:
    case_id: str
    parameters: Mapping[
        str,
        float,
    ]


@dataclass(frozen=True)
class StressMatrixOutcome:
    case_id: str
    result: Any


def build_stress_matrix(
    dimensions: Mapping[
        str,
        tuple[float, ...],
    ],
) -> tuple[
    StressMatrixCase,
    ...,
]:
    if not dimensions:
        raise ValueError(
            "dimensions required"
        )

    names = tuple(
        sorted(dimensions)
    )

    for name in names:
        if not dimensions[name]:
            raise ValueError(
                f"empty dimension: {name}"
            )

    cases = []

    for index, values in enumerate(
        product(
            *(
                dimensions[name]
                for name in names
            )
        )
    ):
        parameters = dict(
            zip(
                names,
                values,
            )
        )

        cases.append(
            StressMatrixCase(
                case_id=(
                    f"stress_case_{index:04d}"
                ),
                parameters=parameters,
            )
        )

    return tuple(
        cases
    )


def run_stress_matrix(
    cases,
    evaluator: Callable[
        [Mapping[str, float]],
        Any,
    ],
) -> tuple[
    StressMatrixOutcome,
    ...,
]:
    return tuple(
        StressMatrixOutcome(
            case_id=case.case_id,
            result=evaluator(
                case.parameters
            ),
        )
        for case in cases
    )
