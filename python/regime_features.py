from dataclasses import dataclass
from statistics import fmean, pstdev

from python.market_regime_config import MarketRegimeConfig
from python.market_regime_contract import validate_regime_input
from python.multi_token_chronological_replay import (
    MultiTokenChronologicalReplay,
)

REGIME_FEATURE_VERSION = "regime_features_v1"


@dataclass(frozen=True)
class RegimeFeatureSnapshot:
    timestamp: str
    address: str
    history_count: int
    source_first_timestamp: str | None
    source_last_timestamp: str | None
    return_volatility_pct: float | None
    trend_return_pct: float | None
    avg_liquidity_usd: float | None
    avg_volume_24h_usd: float | None
    avg_transactions_24h: float | None


class RollingRegimeFeatureCalculator:
    version = REGIME_FEATURE_VERSION

    def __init__(self, config=None):
        self.config = config or MarketRegimeConfig()

    def calculate(self, rows):
        replay = MultiTokenChronologicalReplay(rows)
        history = {}
        output = []

        for event in replay:
            row = dict(event.row)
            validate_regime_input(row)

            token_history = history.setdefault(
                event.address,
                [],
            )

            prior = token_history[
                -self.config.lookback_observations:
            ]

            if prior:
                first_timestamp = prior[0]["timestamp"]
                last_timestamp = prior[-1]["timestamp"]

                prices = [
                    float(item["price"])
                    for item in prior
                ]

                if any(price <= 0 for price in prices):
                    raise ValueError(
                        "historical prices must be positive"
                    )

                returns = [
                    (
                        prices[index]
                        / prices[index - 1]
                        - 1.0
                    ) * 100.0
                    for index in range(1, len(prices))
                ]

                volatility = (
                    pstdev(returns)
                    if returns
                    else 0.0
                )

                trend = (
                    (
                        prices[-1]
                        / prices[0]
                        - 1.0
                    ) * 100.0
                    if len(prices) >= 2
                    else 0.0
                )

                liquidity = fmean(
                    float(item["liquidity_usd"])
                    for item in prior
                )

                volume = fmean(
                    float(item["volume_24h_usd"])
                    for item in prior
                )

                transactions = fmean(
                    int(item["buys_24h"])
                    + int(item["sells_24h"])
                    for item in prior
                )
            else:
                first_timestamp = None
                last_timestamp = None
                volatility = None
                trend = None
                liquidity = None
                volume = None
                transactions = None

            output.append(
                RegimeFeatureSnapshot(
                    timestamp=row["timestamp"],
                    address=row["address"],
                    history_count=len(prior),
                    source_first_timestamp=first_timestamp,
                    source_last_timestamp=last_timestamp,
                    return_volatility_pct=volatility,
                    trend_return_pct=trend,
                    avg_liquidity_usd=liquidity,
                    avg_volume_24h_usd=volume,
                    avg_transactions_24h=transactions,
                )
            )

            token_history.append(row)

        return tuple(output)
