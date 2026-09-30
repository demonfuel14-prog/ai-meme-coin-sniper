from types import SimpleNamespace

from python.regime_train_validation import (
    partition_trades_by_entry_boundary,
)


def trade(timestamp):
    return SimpleNamespace(
        entry_timestamp=timestamp,
    )


def test_trade_partition_uses_entry_time_only():
    train, validation = partition_trades_by_entry_boundary(
        [
            trade("2026-01-01T00:00:00Z"),
            trade("2026-01-01T00:02:00Z"),
        ],
        validation_first_timestamp="2026-01-01T00:01:00Z",
    )

    assert len(train) == 1
    assert len(validation) == 1


def test_boundary_trade_belongs_to_validation():
    train, validation = partition_trades_by_entry_boundary(
        [
            trade("2026-01-01T00:01:00Z"),
        ],
        validation_first_timestamp="2026-01-01T00:01:00Z",
    )

    assert not train
    assert len(validation) == 1
