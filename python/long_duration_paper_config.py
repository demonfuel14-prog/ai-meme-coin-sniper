from dataclasses import dataclass


LONG_DURATION_PAPER_CONFIG_VERSION = (
    "long_duration_paper_config_v1"
)


@dataclass(frozen=True)
class LongDurationPaperConfig:
    window_size: int = 250
    cycles: int = 10
    checkpoint_every_windows: int = 5
    max_consecutive_failures: int = 3
    max_total_failures: int = 10
    evidence_buffer_size: int = 1000

    def __post_init__(self):
        integer_fields = (
            "window_size",
            "cycles",
            "checkpoint_every_windows",
            "max_consecutive_failures",
            "max_total_failures",
            "evidence_buffer_size",
        )

        for name in integer_fields:
            value = getattr(self, name)

            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or value <= 0
            ):
                raise ValueError(
                    f"{name} must be a positive integer"
                )

        if (
            self.max_consecutive_failures
            > self.max_total_failures
        ):
            raise ValueError(
                "consecutive failure limit cannot "
                "exceed total failure limit"
            )
