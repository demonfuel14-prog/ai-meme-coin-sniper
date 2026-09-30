POSITION_PORTFOLIO_RISK_CONTRACT_VERSION = (
    "position_portfolio_risk_contract_v1"
)

PORTFOLIO_RISK_DECISIONS = (
    "ALLOW",
    "CAP",
    "BLOCK",
)

PORTFOLIO_RISK_DIMENSIONS = (
    "single_position_concentration",
    "gross_portfolio_exposure",
    "minimum_cash_reserve",
    "stop_loss_loss_budget",
    "portfolio_drawdown",
)

PORTFOLIO_RISK_SAFETY_BOUNDARIES = (
    "historical_simulation_only",
    "long_only",
    "no_leverage",
    "no_borrowing",
    "entry_risk_only",
    "existing_exit_lifecycle_preserved",
    "no_wallet",
    "no_private_keys",
    "no_seed_phrases",
    "no_real_money",
    "no_automatic_parameter_selection",
    "no_champion_promotion",
    "no_champion_rollback",
)


def validate_portfolio_risk_decision(value):
    if value not in PORTFOLIO_RISK_DECISIONS:
        raise ValueError(
            f"invalid portfolio risk decision: {value}"
        )

    return value
