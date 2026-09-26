from __future__ import annotations

import os
from pathlib import Path


DEFAULT_DATA_DIR = Path("python")

DATA_DIR = Path(
    os.environ.get(
        "DATA_DIR",
        str(DEFAULT_DATA_DIR),
    )
)


def ensure_data_dir() -> Path:
    """
    Make sure the persistent data directory exists.
    """
    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    return DATA_DIR


def data_path(
    *parts: str,
) -> Path:
    """
    Return a path inside the persistent data directory.
    """
    base = ensure_data_dir()

    path = base.joinpath(*parts)

    return path


def ensure_data_subdir(
    *parts: str,
) -> Path:
    """
    Return and create a directory inside the
    persistent data directory.
    """
    path = data_path(*parts)

    path.mkdir(
        parents=True,
        exist_ok=True,
    )

    return path