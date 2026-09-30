from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SINGLETON_VERSION = "production_singleton_v1"

class ProductionSingletonError(RuntimeError):
    pass

class ProductionSingletonGuard:
    def __init__(self, path: Path, metadata: dict[str, Any] | None = None):
        self.path = Path(path)
        self.metadata = dict(metadata or {})
        self._handle = None
        self._locked = False

    def acquire(self) -> "ProductionSingletonGuard":
        if self._locked:
            return self
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle = self.path.open("a+b")
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, BlockingIOError) as exc:
            handle.close()
            raise ProductionSingletonError("Another production runtime already owns the singleton lock") from exc
        record = {
            "version": SINGLETON_VERSION,
            "pid": os.getpid(),
            "acquired_at": datetime.now(timezone.utc).isoformat(),
            **self.metadata,
        }
        payload = (json.dumps(record, sort_keys=True) + "\n").encode("utf-8")
        handle.seek(0)
        handle.truncate()
        handle.write(payload)
        handle.flush()
        try:
            os.fsync(handle.fileno())
        except OSError:
            pass
        self._handle = handle
        self._locked = True
        return self

    def release(self) -> None:
        if not self._locked or self._handle is None:
            return
        handle = self._handle
        try:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()
            self._handle = None
            self._locked = False

    def __enter__(self) -> "ProductionSingletonGuard":
        return self.acquire()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()