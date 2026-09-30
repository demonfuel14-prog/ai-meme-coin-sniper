from dataclasses import dataclass
import math


MULTIPLE_COMPARISON_VERSION = (
    "multiple_comparison_v1"
)


@dataclass(frozen=True)
class AdjustedComparison:
    comparison_id: str
    raw_p_value: float
    adjusted_p_value: float
    rejected_at_alpha: bool


def benjamini_hochberg(
    p_values,
    *,
    alpha=0.05,
):
    if not 0.0 < alpha < 1.0:
        raise ValueError(
            "alpha must be between 0 and 1"
        )

    items = []

    for comparison_id, value in p_values.items():
        value = float(value)

        if not math.isfinite(value):
            raise ValueError(
                "p-values must be finite"
            )

        if not 0.0 <= value <= 1.0:
            raise ValueError(
                "p-values must be in [0, 1]"
            )

        items.append(
            (
                str(comparison_id),
                value,
            )
        )

    if not items:
        raise ValueError(
            "at least one comparison required"
        )

    ranked = sorted(
        items,
        key=lambda item: (
            item[1],
            item[0],
        ),
    )

    count = len(ranked)
    adjusted = [0.0] * count
    running = 1.0

    for index in range(
        count - 1,
        -1,
        -1,
    ):
        rank = index + 1
        raw = ranked[index][1]

        candidate = min(
            1.0,
            raw * count / rank,
        )

        running = min(
            running,
            candidate,
        )

        adjusted[index] = running

    results = []

    for index, (
        comparison_id,
        raw,
    ) in enumerate(ranked):
        corrected = adjusted[index]

        results.append(
            AdjustedComparison(
                comparison_id=comparison_id,
                raw_p_value=raw,
                adjusted_p_value=corrected,
                rejected_at_alpha=(
                    corrected <= alpha
                ),
            )
        )

    return tuple(results)
