from copy import deepcopy
from dataclasses import dataclass, replace

from python.backtest_execution_stress import ExecutionStressScenario
from python.regime_backtest import RegimeBacktestRunner
from python.regime_performance import calculate_regime_performance

REGIME_STRESS_VERSION = "regime_execution_stress_v1"


@dataclass(frozen=True)
class RegimeStressResult:
    scenario: ExecutionStressScenario
    evidence: object
    regime_performance: tuple


class RegimeExecutionStressRunner:
    version = REGIME_STRESS_VERSION

    def run(
        self,
        *,
        dataset_id,
        rows,
        base_config,
        scenarios,
        regime_config=None,
    ):
        original_rows = tuple(
            deepcopy(dict(row))
            for row in rows
        )

        output = []

        for scenario in tuple(scenarios):
            execution_rows = []

            for row in original_rows:
                stressed = deepcopy(row)
                stressed["liquidity_usd"] = (
                    float(stressed["liquidity_usd"])
                    * scenario.liquidity_multiplier
                )
                execution_rows.append(stressed)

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

            evidence = RegimeBacktestRunner().run(
                dataset_id=dataset_id,
                rows=execution_rows,
                regime_rows=original_rows,
                config=config,
                regime_config=regime_config,
            )

            output.append(
                RegimeStressResult(
                    scenario=scenario,
                    evidence=evidence,
                    regime_performance=calculate_regime_performance(
                        evidence.trades
                    ),
                )
            )

        return tuple(output)
