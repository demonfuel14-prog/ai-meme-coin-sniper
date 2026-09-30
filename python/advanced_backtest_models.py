from dataclasses import asdict, dataclass
import math

from python.strategy_parameter_registry import (
    validate_strategy_parameters,
)

ADVANCED_BACKTEST_MODELS_VERSION = "advanced_backtest_models_v1"


@dataclass(frozen=True)
class AdvancedBacktestConfig:
    starting_balance_usd: float = 1000.0
    position_size_usd: float = 100.0
    score_threshold: int = 65
    stop_loss_pct: float = 7.5
    take_profit_pct: float = 20.0
    simulation_seed: int = 0
    max_open_positions: int = 1

    def __post_init__(self):
        for name in ("starting_balance_usd", "position_size_usd"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} must be numeric")
            if not math.isfinite(float(value)) or value <= 0:
                raise ValueError(f"{name} must be finite and greater than zero")

        if self.position_size_usd > self.starting_balance_usd:
            raise ValueError("position_size_usd cannot exceed starting balance")

        if isinstance(self.simulation_seed, bool) or not isinstance(self.simulation_seed, int):
            raise ValueError("simulation_seed must be an integer")

        if isinstance(self.max_open_positions, bool) or not isinstance(self.max_open_positions, int):
            raise ValueError("max_open_positions must be an integer")

        if self.max_open_positions <= 0:
            raise ValueError("max_open_positions must be greater than zero")

        validated = validate_strategy_parameters(
            {
                "score_threshold": self.score_threshold,
                "stop_loss_pct": self.stop_loss_pct,
                "take_profit_pct": self.take_profit_pct,
            },
            require_all=True,
        )

        for name, value in validated.items():
            object.__setattr__(self, name, value)

    def to_dict(self) -> dict:
        return asdict(self)