from dataclasses import asdict, dataclass
import math

MARKET_REGIME_CONFIG_VERSION = "market_regime_config_v1"


@dataclass(frozen=True)
class MarketRegimeConfig:
    lookback_observations: int = 12
    minimum_history: int = 3

    volatility_low_max_pct: float = 2.0
    volatility_high_min_pct: float = 8.0

    trend_bearish_max_pct: float = -5.0
    trend_bullish_min_pct: float = 5.0

    liquidity_thin_max_usd: float = 15000.0
    liquidity_deep_min_usd: float = 75000.0

    activity_quiet_volume_max_usd: float = 10000.0
    activity_elevated_volume_min_usd: float = 100000.0
    activity_quiet_transactions_max: float = 50.0
    activity_elevated_transactions_min: float = 500.0

    def __post_init__(self):
        if not isinstance(self.lookback_observations, int):
            raise ValueError("lookback must be an integer")

        if not isinstance(self.minimum_history, int):
            raise ValueError("minimum history must be an integer")

        if self.lookback_observations < 2:
            raise ValueError("lookback must be at least two")

        if self.minimum_history < 2:
            raise ValueError("minimum history must be at least two")

        if self.minimum_history > self.lookback_observations:
            raise ValueError("minimum history cannot exceed lookback")

        numeric = (
            self.volatility_low_max_pct,
            self.volatility_high_min_pct,
            self.trend_bearish_max_pct,
            self.trend_bullish_min_pct,
            self.liquidity_thin_max_usd,
            self.liquidity_deep_min_usd,
            self.activity_quiet_volume_max_usd,
            self.activity_elevated_volume_min_usd,
            self.activity_quiet_transactions_max,
            self.activity_elevated_transactions_min,
        )

        if any(not math.isfinite(float(value)) for value in numeric):
            raise ValueError("regime thresholds must be finite")

        if not (
            0 <= self.volatility_low_max_pct
            < self.volatility_high_min_pct
        ):
            raise ValueError("invalid volatility thresholds")

        if not (
            self.trend_bearish_max_pct
            < self.trend_bullish_min_pct
        ):
            raise ValueError("invalid trend thresholds")

        if not (
            0 <= self.liquidity_thin_max_usd
            < self.liquidity_deep_min_usd
        ):
            raise ValueError("invalid liquidity thresholds")

        if not (
            0 <= self.activity_quiet_volume_max_usd
            < self.activity_elevated_volume_min_usd
        ):
            raise ValueError("invalid volume thresholds")

        if not (
            0 <= self.activity_quiet_transactions_max
            < self.activity_elevated_transactions_min
        ):
            raise ValueError("invalid transaction thresholds")

    def to_dict(self):
        return asdict(self)
