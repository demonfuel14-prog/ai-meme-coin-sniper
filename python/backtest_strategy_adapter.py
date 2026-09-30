from dataclasses import dataclass
from typing import Mapping

from python.strategy import calculate_score

BACKTEST_STRATEGY_ADAPTER_VERSION = "backtest_strategy_adapter_v1"


@dataclass(frozen=True)
class BacktestStrategySignal:
    score: int
    score_threshold: int
    passes_entry: bool


class HistoricalStrategyAdapter:
    version = BACKTEST_STRATEGY_ADAPTER_VERSION

    def evaluate(
        self,
        observation: Mapping,
        *,
        score_threshold: int,
    ) -> BacktestStrategySignal:
        score = calculate_score(
            observation["liquidity_usd"],
            observation["volume_24h_usd"],
            observation["buys_24h"],
            observation["sells_24h"],
        )

        return BacktestStrategySignal(
            score=score,
            score_threshold=score_threshold,
            passes_entry=score >= score_threshold,
        )