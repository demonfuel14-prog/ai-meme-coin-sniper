from dataclasses import dataclass
import math


PAPER_SOAK_INVARIANTS_VERSION = (
    "paper_soak_invariants_v1"
)


@dataclass(frozen=True)
class PaperSoakInvariantReport:
    passed: bool
    violations: tuple[str, ...]


def check_paper_soak_invariants(
    result,
):
    violations = []

    if result.rows_processed < 0:
        violations.append(
            "negative_rows_processed"
        )

    if result.windows_completed < 0:
        violations.append(
            "negative_windows_completed"
        )

    if (
        result.windows_completed
        > result.windows_planned
    ):
        violations.append(
            "completed_exceeds_planned"
        )

    indices = [
        item.index
        for item in result.window_results
    ]

    if indices != sorted(indices):
        violations.append(
            "window_order_violation"
        )

    if len(indices) != len(set(indices)):
        violations.append(
            "duplicate_window_index"
        )

    for key, value in (
        result.final_state.items()
    ):
        if (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and not math.isfinite(float(value))
        ):
            violations.append(
                f"non_finite_state:{key}"
            )

    cash = result.final_state.get(
        "cash_usd"
    )

    if (
        cash is not None
        and cash < -1e-9
    ):
        violations.append(
            "negative_cash"
        )

    equity = result.final_state.get(
        "equity_usd"
    )

    if (
        equity is not None
        and equity < -1e-9
    ):
        violations.append(
            "negative_equity"
        )

    return PaperSoakInvariantReport(
        passed=not violations,
        violations=tuple(violations),
    )
