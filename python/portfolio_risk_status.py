from pathlib import Path

from python.portfolio_risk_storage import (
    PortfolioRiskEvidenceStore,
)

PORTFOLIO_RISK_STATUS_VERSION = (
    "portfolio_risk_status_v1"
)


def build_portfolio_risk_status(root):
    root = Path(root)

    if not root.exists():
        return {
            "version": (
                PORTFOLIO_RISK_STATUS_VERSION
            ),
            "status": "NO_RESULTS",
            "read_only": True,
            "verified_count": 0,
            "invalid_count": 0,
            "batches": [],
        }

    store = PortfolioRiskEvidenceStore(
        root
    )

    verified = []
    invalid = []

    for path in sorted(
        root.glob("prb_*.json")
    ):
        batch_id = path.stem

        try:
            document = store.load(
                batch_id
            )

            batch = document["batch"]

            verified.append({
                "batch_id": batch_id,
                "dataset_id": (
                    batch["dataset_id"]
                ),
                "fingerprint": (
                    batch["fingerprint"]
                ),
                "seed_count": len(
                    batch["seeds"]
                ),
                "status": "VERIFIED",
            })
        except Exception as exc:
            invalid.append({
                "batch_id": batch_id,
                "status": "INVALID",
                "error_type": (
                    type(exc).__name__
                ),
            })

    return {
        "version": (
            PORTFOLIO_RISK_STATUS_VERSION
        ),
        "status": (
            "DEGRADED"
            if invalid
            else (
                "HEALTHY"
                if verified
                else "NO_RESULTS"
            )
        ),
        "read_only": True,
        "verified_count": len(verified),
        "invalid_count": len(invalid),
        "batches": verified + invalid,
    }
