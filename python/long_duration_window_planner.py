from python.long_duration_paper_models import (
    PaperSoakWindow,
)


LONG_DURATION_WINDOW_PLANNER_VERSION = (
    "long_duration_window_planner_v1"
)


def plan_paper_soak_windows(
    *,
    total_rows: int,
    window_size: int,
    cycles: int,
):
    if (
        not isinstance(total_rows, int)
        or isinstance(total_rows, bool)
        or total_rows <= 0
    ):
        raise ValueError(
            "total_rows must be a positive integer"
        )

    if (
        not isinstance(window_size, int)
        or isinstance(window_size, bool)
        or window_size <= 0
    ):
        raise ValueError(
            "window_size must be a positive integer"
        )

    if (
        not isinstance(cycles, int)
        or isinstance(cycles, bool)
        or cycles <= 0
    ):
        raise ValueError(
            "cycles must be a positive integer"
        )

    windows = []
    index = 0

    for cycle in range(cycles):
        for start in range(
            0,
            total_rows,
            window_size,
        ):
            end = min(
                start + window_size,
                total_rows,
            )

            windows.append(
                PaperSoakWindow(
                    index=index,
                    cycle=cycle,
                    start=start,
                    end=end,
                )
            )

            index += 1

    return tuple(windows)
