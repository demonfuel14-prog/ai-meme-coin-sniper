TOKEN_RISK_CONTRACT_VERSION = "token_risk_contract_v1"

TOKEN_RISK_INPUT_FIELDS = (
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

RISK_CLASSIFICATIONS = (
    "PASS",
    "WARN",
    "BLOCK",
)

UNAVAILABLE_RISK_CHECKS = (
    "holder_concentration",
    "mint_authority",
    "freeze_authority",
    "honeypot_status",
    "contract_audit",
    "developer_wallet_activity",
)

SAFETY_BOUNDARIES = (
    "historical_simulation_only",
    "entry_filter_only",
    "no_wallet",
    "no_real_money",
    "no_fabricated_onchain_evidence",
    "no_automatic_parameter_selection",
    "no_champion_promotion",
    "no_champion_rollback",
)


def validate_token_risk_input(row):
    missing = [
        field
        for field in TOKEN_RISK_INPUT_FIELDS
        if field not in row
    ]

    if missing:
        raise ValueError(
            "missing token-risk fields: " + ", ".join(missing)
        )

    return True
