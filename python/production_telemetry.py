from __future__ import annotations

import os
import shutil
import time
from pathlib import Path
from typing import Any

TELEMETRY_VERSION = "production_telemetry_v1"
_PROCESS_STARTED_MONOTONIC = time.monotonic()


def collect_runtime_telemetry(data_dir: Path) -> dict[str, Any]:
    base = Path(data_dir)
    # Resolve the actual persistent filesystem before measuring capacity.
    # On overlay/container runtimes, disk_usage(/data) can occasionally report
    # the host/overlay filesystem rather than the mounted persistent volume,
    # causing Phase 16 free-space alerts to flap even when application data is
    # stable. Resolve the mount point that owns DATA_DIR first.
    probe = base.resolve()
    while probe.parent != probe and not os.path.ismount(probe):
        probe = probe.parent
    usage = shutil.disk_usage(probe)
    rss_bytes = None
    try:
        import resource
        raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        rss_bytes = int(raw * 1024) if os.name != "darwin" else int(raw)
    except (ImportError, OSError, ValueError):
        pass
    try:
        load = list(os.getloadavg())
    except (AttributeError, OSError):
        load = None
    tracked = {}
    for name in (
        "paper_trade_history.json",
        "simulated_execution_history.jsonl",
        "champion_challenger_history.json",
        "champion_challenger_shadow_history.json",
    ):
        path = base / name
        tracked[name] = path.stat().st_size if path.exists() else None
    return {
        "version": TELEMETRY_VERSION,
        "pid": os.getpid(),
        "uptime_seconds": round(time.monotonic() - _PROCESS_STARTED_MONOTONIC, 3),
        "max_rss_bytes": rss_bytes,
        "load_average": load,
        "volume_total_bytes": usage.total,
        "volume_used_bytes": usage.used,
        "volume_free_bytes": usage.free,
        "tracked_file_bytes": tracked,
    }