MARKET_REGIME_CONTRACT_VERSION = "market_regime_contract_v1"

REQUIRED_REGIME_INPUT_FIELDS = (
    "timestamp",
    "address",
    "name",
    "symbol",
    "price",
    "liquidity_usd",
    "volume_24h_usd",
    "buys_24h",
    "sells_24h",
)

REGIME_DIMENSIONS = (
    "volatility",
    "trend",
    "liquidity",
    "activity",
)

VOLATILITY_LABELS = (
    "INSUFFICIENT",
    "LOW",
    "NORMAL",
    "HIGH",
)

TREND_LABELS = (
    "INSUFFICIENT",
    "BEARISH",
    "SIDEWAYS",
    "BULLISH",
)

LIQUIDITY_LABELS = (
    "INSUFFICIENT",
    "THIN",
    "NORMAL",
    "DEEP",
)

ACTIVITY_LABELS = (
    "INSUFFICIENT",
    "QUIET",
    "NORMAL",
    "ELEVATED",
)

SAFETY_BOUNDARIES = (
    "historical_read_only",
    "past_only_features",
    "no_future_leakage",
    "no_wallet",
    "no_real_money",
    "no_champion_promotion",
    "no_champion_rollback",
    "no_automatic_parameter_selection",
    "no_regime_driven_execution",
)


def validate_regime_input(row):
    missing = [
        field
        for field in REQUIRED_REGIME_INPUT_FIELDS
        if field not in row
    ]

    if missing:
        raise ValueError(
            "missing regime fields: " + ", ".join(missing)
        )

    return True
