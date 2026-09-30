from dataclasses import dataclass
import math


HISTORICAL_DATA_FAILURE_STRESS_VERSION = (
    "historical_data_failure_stress_v1"
)

REQUIRED_FIELDS = (
    "timestamp",
    "address",
    "price",
    "liquidity_usd",
)


@dataclass(frozen=True)
class HistoricalDataStressReport:
    rows: int
    invalid_rows: int
    duplicate_rows: int
    out_of_order_rows: int
    clean: bool


def audit_historical_rows(
    rows,
) -> HistoricalDataStressReport:
    rows = tuple(
        dict(row)
        for row in rows
    )

    invalid = 0
    duplicate = 0
    out_of_order = 0

    seen = set()
    previous = None

    for row in rows:
        if any(
            field not in row
            for field in REQUIRED_FIELDS
        ):
            invalid += 1
            continue

        try:
            price = float(
                row["price"]
            )

            liquidity = float(
                row["liquidity_usd"]
            )
        except (TypeError, ValueError):
            invalid += 1
            continue

        if (
            not math.isfinite(price)
            or not math.isfinite(liquidity)
            or price <= 0
            or liquidity < 0
        ):
            invalid += 1

        identity = (
            str(row["address"]),
            str(row["timestamp"]),
        )

        if identity in seen:
            duplicate += 1

        seen.add(identity)

        ordering = (
            str(row["timestamp"]),
            str(row["address"]),
        )

        if (
            previous is not None
            and ordering < previous
        ):
            out_of_order += 1

        previous = ordering

    return HistoricalDataStressReport(
        rows=len(rows),
        invalid_rows=invalid,
        duplicate_rows=duplicate,
        out_of_order_rows=out_of_order,
        clean=(
            invalid == 0
            and duplicate == 0
            and out_of_order == 0
        ),
    )
