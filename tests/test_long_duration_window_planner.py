from python.long_duration_window_planner import (
    plan_paper_soak_windows,
)


def test_window_planner_is_deterministic():
    first = plan_paper_soak_windows(
        total_rows=525,
        window_size=250,
        cycles=2,
    )

    second = plan_paper_soak_windows(
        total_rows=525,
        window_size=250,
        cycles=2,
    )

    assert first == second
    assert len(first) == 6


def test_window_planner_preserves_cycle_boundaries():
    windows = plan_paper_soak_windows(
        total_rows=525,
        window_size=250,
        cycles=2,
    )

    assert windows[0].cycle == 0
    assert windows[0].start == 0
    assert windows[0].end == 250

    assert windows[2].cycle == 0
    assert windows[2].start == 500
    assert windows[2].end == 525

    assert windows[3].cycle == 1
    assert windows[3].start == 0

    assert windows[-1].end == 525
