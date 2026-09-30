from datetime import datetime

REGIME_LOOKAHEAD_GUARD_VERSION = "regime_lookahead_guard_v1"


def _timestamp(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("timestamp must use UTC Z format")

    return datetime.fromisoformat(
        value[:-1] + "+00:00"
    )


def validate_feature_snapshots(snapshots):
    for snapshot in snapshots:
        if snapshot.history_count == 0:
            if snapshot.source_last_timestamp is not None:
                raise ValueError(
                    "zero-history snapshot has a source timestamp"
                )
            continue

        if snapshot.source_last_timestamp is None:
            raise ValueError(
                "historical snapshot missing source timestamp"
            )

        if _timestamp(snapshot.source_last_timestamp) >= _timestamp(
            snapshot.timestamp
        ):
            raise ValueError(
                "look-ahead leakage detected"
            )

    return True


def assert_future_invariance(
    calculator,
    *,
    prefix_rows,
    future_rows,
):
    prefix_rows = tuple(prefix_rows)
    future_rows = tuple(future_rows)

    if not prefix_rows or not future_rows:
        raise ValueError(
            "prefix and future observations are required"
        )

    prefix = calculator.calculate(prefix_rows)
    combined = calculator.calculate(
        prefix_rows + future_rows
    )

    prefix_map = {
        (item.address, item.timestamp): item
        for item in prefix
    }

    combined_map = {
        (item.address, item.timestamp): item
        for item in combined
    }

    for key, expected in prefix_map.items():
        if combined_map.get(key) != expected:
            raise ValueError(
                "future observations changed historical features"
            )

    validate_feature_snapshots(combined)
    return True
