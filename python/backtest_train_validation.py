from dataclasses import dataclass
from datetime import datetime

from python.advanced_backtest_models import AdvancedBacktestConfig
from python.backtest_parameter_variation import (
    BacktestParameterSet,
    BacktestParameterVariationRunner,
    ParameterVariationResult,
)

PROTECTED_BACKTEST_SPLIT_VERSION = "protected_backtest_split_v1"


class BacktestSplitError(ValueError):
    pass


@dataclass(frozen=True)
class ProtectedDatasetSplit:
    train_rows: tuple[dict, ...]
    validation_rows: tuple[dict, ...]
    train_last_timestamp: str
    validation_first_timestamp: str


@dataclass(frozen=True)
class ProtectedEvaluationResult:
    parameters: BacktestParameterSet
    train: ParameterVariationResult
    validation: ParameterVariationResult


def _timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise BacktestSplitError("timestamp must be UTC Z format")
    return datetime.fromisoformat(value[:-1] + "+00:00")


def protected_chronological_split(
    rows,
    *,
    train_fraction: float = 0.70,
) -> ProtectedDatasetSplit:
    if not 0 < train_fraction < 1:
        raise BacktestSplitError("train_fraction must be between zero and one")

    copied = tuple(dict(row) for row in rows)

    if len(copied) < 2:
        raise BacktestSplitError("at least two observations required")

    timestamps = sorted(
        {
            row["timestamp"]
            for row in copied
        },
        key=_timestamp,
    )

    if len(timestamps) < 2:
        raise BacktestSplitError(
            "at least two distinct timestamps required"
        )

    split_index = int(
        len(timestamps) * train_fraction
    )

    split_index = max(
        1,
        min(split_index, len(timestamps) - 1),
    )

    validation_first = timestamps[split_index]

    train = tuple(
        row
        for row in copied
        if _timestamp(row["timestamp"])
        < _timestamp(validation_first)
    )

    validation = tuple(
        row
        for row in copied
        if _timestamp(row["timestamp"])
        >= _timestamp(validation_first)
    )

    if not train or not validation:
        raise BacktestSplitError("split produced an empty partition")

    train_last = max(
        (row["timestamp"] for row in train),
        key=_timestamp,
    )

    if _timestamp(train_last) >= _timestamp(validation_first):
        raise BacktestSplitError("train/validation overlap detected")

    train_keys = {
        (row["address"], row["timestamp"])
        for row in train
    }

    validation_keys = {
        (row["address"], row["timestamp"])
        for row in validation
    }

    if train_keys & validation_keys:
        raise BacktestSplitError("observation leakage detected")

    return ProtectedDatasetSplit(
        train_rows=train,
        validation_rows=validation,
        train_last_timestamp=train_last,
        validation_first_timestamp=validation_first,
    )


class ProtectedTrainValidationRunner:
    def __init__(self, variation_runner=None):
        self.runner = (
            variation_runner
            or BacktestParameterVariationRunner()
        )

    def run(
        self,
        *,
        dataset_id: str,
        rows,
        base_config: AdvancedBacktestConfig,
        parameter_sets,
        train_fraction: float = 0.70,
    ) -> tuple[ProtectedEvaluationResult, ...]:
        split = protected_chronological_split(
            rows,
            train_fraction=train_fraction,
        )

        parameters = tuple(parameter_sets)

        train_results = self.runner.run(
            dataset_id=dataset_id + ":train",
            rows=split.train_rows,
            base_config=base_config,
            parameter_sets=parameters,
        )

        validation_results = self.runner.run(
            dataset_id=dataset_id + ":validation",
            rows=split.validation_rows,
            base_config=base_config,
            parameter_sets=parameters,
        )

        return tuple(
            ProtectedEvaluationResult(
                parameters=parameters[index],
                train=train_results[index],
                validation=validation_results[index],
            )
            for index in range(len(parameters))
        )