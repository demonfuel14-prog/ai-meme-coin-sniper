import hashlib

from python.long_duration_paper_config import (
    LongDurationPaperConfig,
)
from python.long_duration_paper_models import (
    PaperSoakIncident,
    PaperSoakRunResult,
    PaperSoakWindowResult,
)
from python.long_duration_window_planner import (
    plan_paper_soak_windows,
)
from python.paper_soak_checkpoint import (
    create_paper_soak_checkpoint,
    validate_paper_soak_checkpoint,
)


LONG_DURATION_PAPER_RUNNER_VERSION = (
    "long_duration_paper_runner_v1"
)


def _incident_id(
    index,
    category,
    message,
):
    payload = (
        f"{index}|{category}|{message}"
    ).encode("utf-8")

    return (
        "psi_"
        + hashlib.sha256(
            payload
        ).hexdigest()[:24]
    )


class LongDurationPaperRunner:
    def __init__(self, config=None):
        self.config = (
            config
            or LongDurationPaperConfig()
        )

    def run(
        self,
        *,
        rows,
        evaluator,
        initial_state=None,
        checkpoint=None,
    ):
        rows = tuple(
            dict(row)
            for row in rows
        )

        if not rows:
            raise ValueError(
                "rows required"
            )

        if not callable(evaluator):
            raise TypeError(
                "evaluator must be callable"
            )

        windows = plan_paper_soak_windows(
            total_rows=len(rows),
            window_size=self.config.window_size,
            cycles=self.config.cycles,
        )

        if checkpoint is not None:
            validate_paper_soak_checkpoint(
                rows=rows,
                checkpoint=checkpoint,
            )

            start_window = (
                checkpoint.next_window_index
            )

            if start_window > len(windows):
                raise ValueError(
                    "checkpoint exceeds planned windows"
                )

            rows_processed = (
                checkpoint.rows_processed
            )

            state = dict(
                checkpoint.state
            )

        else:
            start_window = 0
            rows_processed = 0

            state = dict(
                initial_state or {}
            )

        results = []
        checkpoints = []
        incidents = []

        failures = 0
        consecutive_failures = 0
        stopped_early = False

        for window in windows[start_window:]:
            batch = rows[
                window.start:
                window.end
            ]

            try:
                output = evaluator(
                    batch,
                    dict(state),
                    window,
                )

                if (
                    not isinstance(output, tuple)
                    or len(output) != 2
                ):
                    raise ValueError(
                        "evaluator must return "
                        "(metrics, state)"
                    )

                metrics, new_state = output

                if not isinstance(metrics, dict):
                    metrics = dict(metrics)

                if not isinstance(new_state, dict):
                    new_state = dict(new_state)

                state = new_state

                result = PaperSoakWindowResult(
                    index=window.index,
                    cycle=window.cycle,
                    rows_processed=len(batch),
                    passed=True,
                    metrics=metrics,
                )

                consecutive_failures = 0

            except Exception as exc:
                failures += 1
                consecutive_failures += 1

                message = (
                    f"{type(exc).__name__}: {exc}"
                )

                result = PaperSoakWindowResult(
                    index=window.index,
                    cycle=window.cycle,
                    rows_processed=0,
                    passed=False,
                    metrics={},
                    error=message,
                )

                incidents.append(
                    PaperSoakIncident(
                        incident_id=_incident_id(
                            window.index,
                            "WINDOW_FAILURE",
                            message,
                        ),
                        window_index=window.index,
                        category="WINDOW_FAILURE",
                        message=message,
                    )
                )

            results.append(result)

            if result.passed:
                rows_processed += len(batch)

            next_index = window.index + 1

            if (
                next_index
                % self.config.checkpoint_every_windows
                == 0
            ):
                checkpoints.append(
                    create_paper_soak_checkpoint(
                        rows=rows,
                        next_window_index=next_index,
                        rows_processed=rows_processed,
                        state=state,
                    )
                )

            if (
                failures
                >= self.config.max_total_failures
                or consecutive_failures
                >= self.config.max_consecutive_failures
            ):
                stopped_early = True
                break

        return PaperSoakRunResult(
            version=LONG_DURATION_PAPER_RUNNER_VERSION,
            total_source_rows=len(rows),
            windows_planned=len(windows),
            windows_completed=len(results),
            rows_processed=rows_processed,
            failures=failures,
            stopped_early=stopped_early,
            final_state=dict(state),
            window_results=tuple(results),
            checkpoints=tuple(checkpoints),
            incidents=tuple(incidents),
        )
