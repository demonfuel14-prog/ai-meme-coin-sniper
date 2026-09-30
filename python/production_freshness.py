from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

FRESHNESS_VERSION = "production_freshness_v1"


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def evaluate_scanner_freshness(runtime_state: dict[str, Any], *, scan_interval_seconds: int, now: datetime | None = None) -> dict[str, Any]:
    current = datetime.now(timezone.utc) if now is None else now.astimezone(timezone.utc)
    last = _parse_timestamp(runtime_state.get("last_scan_success_at"))
    threshold = max(300, int(scan_interval_seconds) * 5)
    if last is None:
        failures = int(runtime_state.get("consecutive_scan_failures", 0) or 0)
        status = "STARTING" if failures < 3 else "STALE"
        return {"version": FRESHNESS_VERSION, "status": status, "age_seconds": None, "max_age_seconds": threshold}
    age = max(0.0, (current - last).total_seconds())
    return {"version": FRESHNESS_VERSION, "status": "FRESH" if age <= threshold else "STALE", "age_seconds": round(age, 3), "max_age_seconds": threshold}