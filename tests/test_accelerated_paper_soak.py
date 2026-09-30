from python.accelerated_paper_soak import (
    run_accelerated_paper_soak,
)


def evaluator(rows, state, window):
    observations = (
        state.get(
            "observations",
            0,
        )
        + len(rows)
    )

    equity = state.get(
        "equity_usd",
        1000.0,
    )

    return (
        {
            "observations":
                observations,
            "window":
                window.index,
        },
        {
            "observations":
                observations,
            "cash_usd":
                equity,
            "equity_usd":
                equity,
        },
    )


def test_100_cycle_accelerated_soak():
    rows = tuple(
        {"x": index}
        for index in range(1000)
    )

    evidence = run_accelerated_paper_soak(
        rows=rows,
        evaluator=evaluator,
        initial_state={
            "cash_usd": 1000.0,
            "equity_usd": 1000.0,
        },
        window_size=100,
        cycles=100,
    )

    result = evidence["result"]

    assert (
        result.windows_completed
        == 1000
    )

    assert (
        result.rows_processed
        == 100000
    )

    assert result.failures == 0
    assert result.stopped_early is False

    assert (
        result.final_state[
            "observations"
        ]
        == 100000
    )

    assert (
        evidence["health"].status
        == "HEALTHY"
    )

    assert (
        evidence["invariants"].passed
        is True
    )
