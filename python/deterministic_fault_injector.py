import hashlib


DETERMINISTIC_FAULT_INJECTOR_VERSION = (
    "deterministic_fault_injector_v1"
)


class DeterministicFaultInjector:
    def __init__(self, seed: int):
        if (
            not isinstance(seed, int)
            or isinstance(seed, bool)
        ):
            raise ValueError(
                "seed must be an integer"
            )

        self.seed = seed

    def unit_value(
        self,
        *,
        scenario_id: str,
        event_index: int,
        channel: str,
    ) -> float:
        if (
            not scenario_id
            or not channel
            or event_index < 0
        ):
            raise ValueError(
                "invalid deterministic fault identity"
            )

        payload = (
            f"{self.seed}|"
            f"{scenario_id}|"
            f"{event_index}|"
            f"{channel}"
        ).encode()

        value = int.from_bytes(
            hashlib.sha256(
                payload
            ).digest()[:8],
            "big",
        )

        return value / float(2**64)

    def should_inject(
        self,
        *,
        scenario_id: str,
        event_index: int,
        channel: str,
        probability: float,
    ) -> bool:
        if not 0 <= probability <= 1:
            raise ValueError(
                "probability must be between 0 and 1"
            )

        return self.unit_value(
            scenario_id=scenario_id,
            event_index=event_index,
            channel=channel,
        ) < probability
