from dataclasses import dataclass, replace

from python.advanced_backtest_engine import (
    AdvancedBacktestEngine,
    AdvancedBacktestResult,
)
from python.advanced_backtest_models import AdvancedBacktestConfig

BACKTEST_PARAMETER_VARIATION_VERSION = "backtest_parameter_variation_v1"


@dataclass(frozen=True)
class BacktestParameterSet:
    score_threshold: int
    stop_loss_pct: float
    take_profit_pct: float


@dataclass(frozen=True)
class ParameterVariationResult:
    parameters: BacktestParameterSet
    result: AdvancedBacktestResult


class BacktestParameterVariationRunner:
    """
    Evidence generator only.

    Results remain in caller-supplied order.
    This class does not rank, select, promote, or recommend parameters.
    """

    def __init__(self, engine=None):
        self.engine = engine or AdvancedBacktestEngine()

    def run(
        self,
        *,
        dataset_id: str,
        rows,
        base_config: AdvancedBacktestConfig,
        parameter_sets,
    ) -> tuple[ParameterVariationResult, ...]:
        outputs = []

        for parameters in tuple(parameter_sets):
            config = replace(
                base_config,
                score_threshold=parameters.score_threshold,
                stop_loss_pct=parameters.stop_loss_pct,
                take_profit_pct=parameters.take_profit_pct,
            )

            result = self.engine.run(
                dataset_id=dataset_id,
                rows=rows,
                config=config,
            )

            outputs.append(
                ParameterVariationResult(
                    parameters=parameters,
                    result=result,
                )
            )

        return tuple(outputs)