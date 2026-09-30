from copy import deepcopy
from dataclasses import dataclass, replace

from python.advanced_backtest_engine import (
    AdvancedBacktestEngine,
    AdvancedBacktestResult,
)
from python.advanced_backtest_models import AdvancedBacktestConfig
from python.execution_simulator import get_execution_model_config

BACKTEST_STRESS_VERSION = "backtest_execution_stress_v1"


@dataclass(frozen=True)
class ExecutionStressScenario:
    name: str
    liquidity_multiplier: float = 1.0
    position_size_multiplier: float = 1.0
    seed_offset: int = 0

    def __post_init__(self):
        if not self.name:
            raise ValueError("scenario name required")
        if self.liquidity_multiplier <= 0:
            raise ValueError("liquidity multiplier must be positive")
        if self.position_size_multiplier <= 0:
            raise ValueError("position multiplier must be positive")


@dataclass(frozen=True)
class ExecutionStressResult:
    scenario: ExecutionStressScenario
    execution_model: dict
    result: AdvancedBacktestResult


class ExecutionStressMatrix:
    def __init__(self, engine=None):
        self.engine = engine or AdvancedBacktestEngine()

    def run(
        self,
        *,
        dataset_id: str,
        rows,
        base_config: AdvancedBacktestConfig,
        scenarios,
    ) -> tuple[ExecutionStressResult, ...]:
        outputs = []

        for scenario in tuple(scenarios):
            stressed_rows = []

            for row in rows:
                copied = deepcopy(dict(row))
                copied["liquidity_usd"] = (
                    float(copied["liquidity_usd"])
                    * scenario.liquidity_multiplier
                )
                stressed_rows.append(copied)

            config = replace(
                base_config,
                position_size_usd=(
                    base_config.position_size_usd
                    * scenario.position_size_multiplier
                ),
                simulation_seed=(
                    base_config.simulation_seed
                    + scenario.seed_offset
                ),
            )

            result = self.engine.run(
                dataset_id=dataset_id,
                rows=stressed_rows,
                config=config,
            )

            outputs.append(
                ExecutionStressResult(
                    scenario=scenario,
                    execution_model=dict(
                        get_execution_model_config()
                    ),
                    result=result,
                )
            )

        return tuple(outputs)