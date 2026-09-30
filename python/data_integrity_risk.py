import math

from python.token_risk_models import RiskFinding

DATA_INTEGRITY_RISK_VERSION = "data_integrity_risk_v1"


def _number(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None

    return value if math.isfinite(value) else None


def detect_data_integrity_risk(row):
    findings = []

    price = _number(row.get("price"))
    liquidity = _number(row.get("liquidity_usd"))
    volume = _number(row.get("volume_24h_usd"))
    buys = _number(row.get("buys_24h"))
    sells = _number(row.get("sells_24h"))

    checks = (
        ("INVALID_PRICE", price, lambda v: v is None or v <= 0),
        ("INVALID_LIQUIDITY", liquidity, lambda v: v is None or v < 0),
        ("INVALID_VOLUME", volume, lambda v: v is None or v < 0),
        ("INVALID_BUYS", buys, lambda v: v is None or v < 0),
        ("INVALID_SELLS", sells, lambda v: v is None or v < 0),
    )

    for code, value, invalid in checks:
        if invalid(value):
            findings.append(
                RiskFinding(
                    code=code,
                    severity="BLOCK",
                    score=100,
                    observed_value=value,
                    threshold="valid_nonnegative_market_data",
                    description="Historical market data failed integrity validation.",
                )
            )

    if not isinstance(row.get("address"), str) or not row["address"].strip():
        findings.append(
            RiskFinding(
                code="INVALID_ADDRESS",
                severity="BLOCK",
                score=100,
                observed_value=row.get("address"),
                threshold="non_empty_string",
                description="Token address is missing or invalid.",
            )
        )

    if not isinstance(row.get("symbol"), str) or not row["symbol"].strip():
        findings.append(
            RiskFinding(
                code="INVALID_SYMBOL",
                severity="BLOCK",
                score=100,
                observed_value=row.get("symbol"),
                threshold="non_empty_string",
                description="Token symbol is missing or invalid.",
            )
        )

    return tuple(findings)
