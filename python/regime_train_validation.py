from dataclasses import dataclass
from datetime import datetime

from python.backtest_train_validation import protected_chronological_split
from python.regime_backtest import RegimeBacktestRunner
from python.regime_performance import calculate_regime_performance

REGIME_VALIDATION_VERSION = "protected_regime_validation_v1"


def _timestamp(value):
    return datetime.fromisoformat(
        value[:-1] + "+00:00"
    )


def partition_trades_by_entry_boundary(
    trades,
    *,
    validation_first_timestamp,
):
    boundary = _timestamp(validation_first_timestamp)

    train = []
    validation = []

    for trade in trades:
        if _timestamp(trade.entry_timestamp) < boundary:
            train.append(trade)
        else:
            validation.append(trade)

    return tuple(train), tuple(validation)


@dataclass(frozen=True)
class ProtectedRegimeEvaluation:
    version: str
    validation_first_timestamp: str
    train_trades: tuple
    validation_trades: tuple
    train_performance: tuple
    validation_performance: tuple
    full_evidence: object


class ProtectedRegimeValidationRunner:
    version = REGIME_VALIDATION_VERSION

    def run(
        self,
        *,
        dataset_id,
        rows,
        config,
        train_fraction=0.70,
        regime_config=None,
    ):
        split = protected_chronological_split(
            rows,
            train_fraction=train_fraction,
        )

        evidence = RegimeBacktestRunner().run(
            dataset_id=dataset_id,
            rows=rows,
            config=config,
            regime_config=regime_config,
        )

        train, validation = partition_trades_by_entry_boundary(
            evidence.trades,
            validation_first_timestamp=(
                split.validation_first_timestamp
            ),
        )

        return ProtectedRegimeEvaluation(
            version=self.version,
            validation_first_timestamp=(
                split.validation_first_timestamp
            ),
            train_trades=train,
            validation_trades=validation,
            train_performance=calculate_regime_performance(train),
            validation_performance=calculate_regime_performance(
                validation
            ),
            full_evidence=evidence,
        )
