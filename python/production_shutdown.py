from __future__ import annotations

import json
import os
import signal
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

SHUTDOWN_VERSION = "production_shutdown_v1"
_shutdown_event = threading.Event()
_shutdown_reason = ""


def request_shutdown(reason: str = "requested") -> None:
    global _shutdown_reason
    _shutdown_reason = str(reason)
    _shutdown_event.set()


def shutdown_requested() -> bool:
    return _shutdown_event.is_set()


def shutdown_reason() -> str:
    return _shutdown_reason


def wait_for_shutdown(timeout: float) -> bool:
    return _shutdown_event.wait(max(0.0, float(timeout)))


def reset_shutdown_for_tests() -> None:
    global _shutdown_reason
    _shutdown_reason = ""
    _shutdown_event.clear()


def write_shutdown_checkpoint(data_dir: Path, *, reason: str, identity: dict[str, Any] | None = None) -> Path:
    base = Path(data_dir)
    base.mkdir(parents=True, exist_ok=True)
    target = base / "production_shutdown_checkpoint.json"
    record = {
        "version": SHUTDOWN_VERSION,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "pid": os.getpid(),
        "reason": str(reason),
        "identity": dict(identity or {}),
    }
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=base)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(record, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, target)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    return target


def install_termination_handlers(callback: Callable[[str], None] | None = None) -> None:
    def handler(signum, frame):
        name = signal.Signals(signum).name
        request_shutdown(name)
        if callback is not None:
            try:
                callback(name)
            except Exception:
                pass
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, handler)
    signal.signal(signal.SIGINT, handler)