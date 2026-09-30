from dataclasses import dataclass, replace

from python.token_risk_comparison import TokenRiskComparisonRunner

TOKEN_RISK_MATRIX_VERSION = "token_risk_matrix_v1"


@dataclass(frozen=True)
class TokenRiskScenario:
    name: str
    liquidity_warning_usd: float | None = None
    sell_buy_ratio_warning: float | None = None
    turnover_warning: float | None = None


@dataclass(frozen=True)
class TokenRiskScenarioResult:
    scenario: TokenRiskScenario
    comparison: object


class TokenRiskScenarioRunner:
    version = TOKEN_RISK_MATRIX_VERSION

    def run(
        self,
        *,
        dataset_id,
        rows,
        backtest_config,
        base_risk_config,
        scenarios,
    ):
        output = []

        for scenario in tuple(scenarios):
            changes = {}

            for field in (
                "liquidity_warning_usd",
                "sell_buy_ratio_warning",
                "turnover_warning",
            ):
                value = getattr(scenario, field)

                if value is not None:
                    changes[field] = value

            risk_config = replace(
                base_risk_config,
                **changes,
            )

            comparison = TokenRiskComparisonRunner().run(
                dataset_id=dataset_id,
                rows=rows,
                config=backtest_config,
                risk_config=risk_config,
            )

            output.append(
                TokenRiskScenarioResult(
                    scenario=scenario,
                    comparison=comparison,
                )
            )

        return tuple(output)
