from dataclasses import dataclass, asdict
from typing import Optional
from datetime import datetime, timezone
import random
import uuid
import json
from pathlib import Path
from python.storage_paths import data_path

MAX_SLIPPAGE_PCT = 0.05
DEFAULT_SLIPPAGE_PCT = 0.005
DEFAULT_TRADING_FEE_PCT = 0.003
DEFAULT_NETWORK_FEE_USD = 0.01
MIN_LIQUIDITY_USD = 5000.0
MAX_ORDER_LIQUIDITY_RATIO = 0.02
MIN_LATENCY_MS = 100
MAX_LATENCY_MS = 1500
DEFAULT_VOLATILITY_PCT = 0.01
MAX_LATENCY_PRICE_MOVE_PCT = 0.03
TRANSACTION_FAILURE_RATE = 0.02
PARTIAL_FILL_RATE = 0.05
MIN_PARTIAL_FILL_PCT = 0.50
MAX_PARTIAL_FILL_PCT = 0.95

EXECUTION_LOG_PATH = data_path(
    "simulated_execution_history.jsonl"
)

@dataclass
class SimulatedExecution:
    execution_id: str
    created_at: str
    simulation_seed: Optional[int]
    
    
    success: bool
    side: str

    requested_usd: float
    filled_usd: float

    market_price: float
    execution_price: Optional[float]

    slippage_pct: float
    trading_fee_usd: float
    network_fee_usd: float

    latency_ms: int
    latency_price_move_pct: float
    delayed_market_price: Optional[float]

    token_amount: float
    total_fees_usd: float
    cash_change_usd: float

    partial_fill: bool

    failure_reason: Optional[str] = None

def calculate_slippage(
    requested_usd: float,
    liquidity_usd: float | None = None,
) -> float:
    """
    Estimate simulated slippage using order size
    and available liquidity.

    This remains a simulation model and does not
    represent a guaranteed real-world fill.
    """

    if requested_usd <= 0:
        raise ValueError(
            "requested_usd must be greater than 0"
        )

    # Fall back to the original size-based model
    # when liquidity data is unavailable.
    if liquidity_usd is None:
        size_multiplier = requested_usd / 100.0

        slippage = (
            DEFAULT_SLIPPAGE_PCT * size_multiplier
        )

        return min(
            max(slippage, DEFAULT_SLIPPAGE_PCT),
            MAX_SLIPPAGE_PCT,
        )

    if liquidity_usd <= 0:
        raise ValueError(
            "liquidity_usd must be greater than 0"
        )

    order_to_liquidity_ratio = (
        requested_usd / liquidity_usd
    )

    liquidity_impact = (
        order_to_liquidity_ratio * 2.0
    )

    slippage = (
        DEFAULT_SLIPPAGE_PCT
        + liquidity_impact
    )

    return min(
        max(slippage, DEFAULT_SLIPPAGE_PCT),
        MAX_SLIPPAGE_PCT,
    )

def validate_execution_quality(
    requested_usd: float,
    liquidity_usd: float | None,
) -> str | None:
    if liquidity_usd is None:
        return None

    if liquidity_usd <= 0:
        return "invalid_liquidity"

    if liquidity_usd < MIN_LIQUIDITY_USD:
        return "insufficient_liquidity"

    order_liquidity_ratio = (
        requested_usd / liquidity_usd
    )

    if (
        order_liquidity_ratio
        > MAX_ORDER_LIQUIDITY_RATIO
    ):
        return "order_too_large_for_liquidity"

    return None

def calculate_latency_price_move(
    latency_ms: int,
    volatility_pct: float = DEFAULT_VOLATILITY_PCT,
    rng: random.Random | None = None,
) -> float:
    if latency_ms < 0:
        raise ValueError(
            "latency_ms cannot be negative"
        )

    if volatility_pct < 0:
        raise ValueError(
            "volatility_pct cannot be negative"
        )

    latency_seconds = latency_ms / 1000.0

    max_move = min(
        volatility_pct * latency_seconds,
        MAX_LATENCY_PRICE_MOVE_PCT,
    )

    if rng is None:
        rng = random.Random()

    return rng.uniform(
        -max_move,
        max_move,
    )

def calculate_execution_costs(
    side: str,
    filled_usd: float,
    execution_price: float,
    trading_fee_usd: float,
    network_fee_usd: float,
) -> tuple[float, float, float]:

    if execution_price <= 0:
        raise ValueError(
            "execution_price must be greater than 0"
        )

    if filled_usd < 0:
        raise ValueError(
            "filled_usd cannot be negative"
        )

    total_fees_usd = (
        trading_fee_usd
        + network_fee_usd
    )

    token_amount = (
        filled_usd / execution_price
    )

    if side == "buy":
        cash_change_usd = -(
            filled_usd + total_fees_usd
        )

    elif side == "sell":
        cash_change_usd = (
            filled_usd - total_fees_usd
        )

    else:
        raise ValueError(
            "side must be 'buy' or 'sell'"
        )

    return (
        token_amount,
        total_fees_usd,
        cash_change_usd,
    )

def create_execution_metadata(
    simulation_seed: int | None = None,
) -> tuple[str, str, int | None]:

    execution_id = str(uuid.uuid4())

    created_at = datetime.now(
        timezone.utc
    ).isoformat()

    return (
        execution_id,
        created_at,
        simulation_seed,
    )

def log_simulated_execution(
    execution: SimulatedExecution,
) -> None:

    record = asdict(execution)

    with EXECUTION_LOG_PATH.open(
        "a",
        encoding="utf-8",
    ) as file:
        file.write(
            json.dumps(record)
            + "\n"
        )

def summarize_execution_history() -> dict:
    summary = {
        "total_executions": 0,
        "successful_executions": 0,
        "failed_executions": 0,
        "partial_fills": 0,
        "requested_usd": 0.0,
        "filled_usd": 0.0,
        "fill_rate_pct": 0.0,
        "success_rate_pct": 0.0,
        "total_fees_usd": 0.0,
        "average_slippage_pct": 0.0,
        "average_latency_ms": 0.0,
        "failure_reasons": {},
    }

    if not EXECUTION_LOG_PATH.exists():
        return summary

    successful_slippage = 0.0
    successful_latency = 0.0

    with EXECUTION_LOG_PATH.open(
        "r",
        encoding="utf-8",
    ) as file:
        for line in file:
            line = line.strip()

            if not line:
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue

            if not isinstance(record, dict):
                continue

            summary["total_executions"] += 1

            requested_usd = float(
                record.get("requested_usd", 0.0)
                or 0.0
            )

            filled_usd = float(
                record.get("filled_usd", 0.0)
                or 0.0
            )

            summary["requested_usd"] += (
                requested_usd
            )

            summary["filled_usd"] += filled_usd

            summary["total_fees_usd"] += float(
                record.get("total_fees_usd", 0.0)
                or 0.0
            )

            if record.get("partial_fill") is True:
                summary["partial_fills"] += 1

            if record.get("success") is True:
                summary["successful_executions"] += 1

                successful_slippage += float(
                    record.get("slippage_pct", 0.0)
                    or 0.0
                )

                successful_latency += float(
                    record.get("latency_ms", 0.0)
                    or 0.0
                )

            else:
                summary["failed_executions"] += 1

                reason = (
                    record.get("failure_reason")
                    or "unknown"
                )

                failure_reasons = summary[
                    "failure_reasons"
                ]

                failure_reasons[reason] = (
                    failure_reasons.get(reason, 0)
                    + 1
                )

    total = summary["total_executions"]
    successful = summary["successful_executions"]
    requested = summary["requested_usd"]

    if requested > 0:
        summary["fill_rate_pct"] = (
            summary["filled_usd"]
            / requested
            * 100.0
        )

    if total > 0:
        summary["success_rate_pct"] = (
            successful / total * 100.0
        )

    if successful > 0:
        summary["average_slippage_pct"] = (
            successful_slippage
            / successful
            * 100.0
        )

        summary["average_latency_ms"] = (
            successful_latency
            / successful
        )

    for key in (
        "requested_usd",
        "filled_usd",
        "fill_rate_pct",
        "success_rate_pct",
        "total_fees_usd",
        "average_slippage_pct",
        "average_latency_ms",
    ):
        summary[key] = round(
            summary[key],
            6,
        )

    return summary

def finalize_execution(
    execution: SimulatedExecution,
    log_execution: bool,
) -> SimulatedExecution:

    if log_execution:
        log_simulated_execution(
            execution
        )

    return execution

EXECUTION_MODEL_VERSION = "execution_v1"


def get_execution_model_config() -> dict:
    return {
        "version": EXECUTION_MODEL_VERSION,
        "default_network_fee_usd": (
            DEFAULT_NETWORK_FEE_USD
        ),
        "default_slippage_pct": (
            DEFAULT_SLIPPAGE_PCT
        ),
        "default_trading_fee_pct": (
            DEFAULT_TRADING_FEE_PCT
        ),
        "default_volatility_pct": (
            DEFAULT_VOLATILITY_PCT
        ),
        "min_latency_ms": MIN_LATENCY_MS,
        "max_latency_ms": MAX_LATENCY_MS,
        "max_latency_price_move_pct": (
            MAX_LATENCY_PRICE_MOVE_PCT
        ),
        "min_liquidity_usd": MIN_LIQUIDITY_USD,
        "max_order_liquidity_ratio": (
            MAX_ORDER_LIQUIDITY_RATIO
        ),
        "max_slippage_pct": MAX_SLIPPAGE_PCT,
        "partial_fill_rate": PARTIAL_FILL_RATE,
        "min_partial_fill_pct": (
            MIN_PARTIAL_FILL_PCT
        ),
        "max_partial_fill_pct": (
            MAX_PARTIAL_FILL_PCT
        ),
        "transaction_failure_rate": (
            TRANSACTION_FAILURE_RATE
        ),
    }

def simulate_execution(
    side: str,
    market_price: float,
    requested_usd: float,
    liquidity_usd: float | None = None,
    simulation_seed: int | None = None,
    log_execution: bool = False,
    ) -> SimulatedExecution:

    rng = random.Random(
        simulation_seed
    )

    (
        execution_id,
        created_at,
        simulation_seed,
    ) = create_execution_metadata(
        simulation_seed
    )

    side = side.lower()

    if side not in {"buy", "sell"}:
        raise ValueError(
            "side must be 'buy' or 'sell'"
        )

    if market_price <= 0:
        raise ValueError(
            "market_price must be greater than 0"
        )

    # Normalize and validate basic inputs first.
    side = side.lower()

    if side not in {"buy", "sell"}:
        raise ValueError(
            "side must be 'buy' or 'sell'"
        )

    if market_price <= 0:
        raise ValueError(
            "market_price must be greater than 0"
        )

    if requested_usd <= 0:
        raise ValueError(
            "requested_usd must be greater than 0"
        )

        # Keep strict liquidity requirements for buys.
    # Sells are allowed to unwind through positive
    # liquidity and are capped to a safe fraction
    # of the pool below.
    if side == "buy":
        execution_rejection = (
            validate_execution_quality(
                requested_usd,
                liquidity_usd,
            )
        )
    else:
        execution_rejection = None

        if (
            liquidity_usd is not None
            and liquidity_usd <= 0
        ):
            execution_rejection = (
                "invalid_liquidity"
            )

    if execution_rejection is not None:
        return finalize_execution(
            SimulatedExecution(
            execution_id=execution_id,
            created_at=created_at,
            simulation_seed=simulation_seed,
            success=False,
            side=side,
            requested_usd=requested_usd,
            filled_usd=0.0,
            market_price=market_price,
            execution_price=None,
            slippage_pct=0.0,
            trading_fee_usd=0.0,
            network_fee_usd=0.0,
            latency_ms=0,
            latency_price_move_pct=0.0,
            delayed_market_price=None,
            token_amount=0.0,
            total_fees_usd=0.0,
            cash_change_usd=0.0,
            partial_fill=False,
            failure_reason=execution_rejection,
        ),
        log_execution,
    )

    # Simulate execution latency.
    latency_ms = rng.randint(
        MIN_LATENCY_MS,
        MAX_LATENCY_MS,
    )

    # Simulate a failed transaction.
    if rng.random() < TRANSACTION_FAILURE_RATE:
        return finalize_execution(
            SimulatedExecution(
            execution_id=execution_id,
            created_at=created_at,
            simulation_seed=simulation_seed,
            success=False,
            side=side,
            requested_usd=requested_usd,
            filled_usd=0.0,
            market_price=market_price,
            execution_price=None,
            slippage_pct=0.0,
            trading_fee_usd=0.0,
            network_fee_usd=DEFAULT_NETWORK_FEE_USD,
            latency_ms=latency_ms,
            latency_price_move_pct=0.0,
            delayed_market_price=None,
            token_amount=0.0,
            total_fees_usd=DEFAULT_NETWORK_FEE_USD,
            cash_change_usd=-DEFAULT_NETWORK_FEE_USD,
            partial_fill=False,
            failure_reason="transaction_failed",
        ),
        log_execution,
    )

        # Determine whether the order gets a random
    # partial fill.
    random_partial_fill = (
        rng.random() < PARTIAL_FILL_RATE
    )

    if random_partial_fill:
        fill_pct = rng.uniform(
            MIN_PARTIAL_FILL_PCT,
            MAX_PARTIAL_FILL_PCT,
        )
    else:
        fill_pct = 1.0

    filled_usd = requested_usd * fill_pct

    # For sells, never consume more than the
    # configured safe fraction of current liquidity.
    # This lets positions unwind from deteriorating
    # pools instead of becoming permanently stuck.
    liquidity_limited = False

    if (
        side == "sell"
        and liquidity_usd is not None
    ):
        max_liquidity_fill_usd = (
            liquidity_usd
            * MAX_ORDER_LIQUIDITY_RATIO
        )

        if filled_usd > max_liquidity_fill_usd:
            filled_usd = max_liquidity_fill_usd
            liquidity_limited = True

    partial_fill = (
        random_partial_fill
        or liquidity_limited
        or filled_usd < requested_usd
    )

    # Calculate simulated slippage.
    slippage_pct = calculate_slippage(
        filled_usd,
        liquidity_usd,
    )

    # Simulate price movement while the order
    # is waiting to execute.
    latency_price_move_pct = (
    calculate_latency_price_move(
            latency_ms,
            rng=rng,
        )
    )

    delayed_market_price = (
        market_price
        * (1 + latency_price_move_pct)
    )

    # Apply slippage after the latency-driven move.
    if side == "buy":
        execution_price = (
            delayed_market_price
            * (1 + slippage_pct)
        )
    else:
        execution_price = (
            delayed_market_price
            * (1 - slippage_pct)
        )

    # Calculate simulated trading fees.
    trading_fee_usd = (
        filled_usd * DEFAULT_TRADING_FEE_PCT
    )

    (
    token_amount,
    total_fees_usd,
    cash_change_usd,
) = calculate_execution_costs(
    side=side,
    filled_usd=filled_usd,
    execution_price=execution_price,
    trading_fee_usd=trading_fee_usd,
    network_fee_usd=DEFAULT_NETWORK_FEE_USD,
)

    return finalize_execution(
        SimulatedExecution(
        execution_id=execution_id,
        created_at=created_at,
        simulation_seed=simulation_seed,
        success=True,
        side=side,
        requested_usd=round(
            requested_usd,
            8,
        ),
        filled_usd=round(
            filled_usd,
            8,
        ),
        market_price=market_price,
        execution_price=execution_price,
        slippage_pct=slippage_pct,
        trading_fee_usd=round(
            trading_fee_usd,
            8,
        ),
        network_fee_usd=DEFAULT_NETWORK_FEE_USD,
        latency_ms=latency_ms,
        latency_price_move_pct=latency_price_move_pct,
        delayed_market_price=delayed_market_price,
        token_amount=token_amount,
        total_fees_usd=round(
            total_fees_usd,
            8,
        ),
        cash_change_usd=round(
            cash_change_usd,
            8,
        ),
        partial_fill=partial_fill,
    ),
    log_execution,
)