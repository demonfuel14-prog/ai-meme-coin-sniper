from dataclasses import dataclass
from typing import Any, Mapping


LONG_DURATION_PAPER_MODELS_VERSION = (
    "long_duration_paper_models_v1"
)


@dataclass(frozen=True)
class PaperSoakWindow:
    index: int
    cycle: int
    start: int
    end: int


@dataclass(frozen=True)
class PaperSoakWindowResult:
    index: int
    cycle: int
    rows_processed: int
    passed: bool
    metrics: Mapping[str, Any]
    error: str | None = None


@dataclass(frozen=True)
class PaperSoakCheckpoint:
    next_window_index: int
    rows_processed: int
    source_sha256: str
    state: Mapping[str, Any]


@dataclass(frozen=True)
class PaperSoakIncident:
    incident_id: str
    window_index: int
    category: str
    message: str


@dataclass(frozen=True)
class PaperSoakRunResult:
    version: str
    total_source_rows: int
    windows_planned: int
    windows_completed: int
    rows_processed: int
    failures: int
    stopped_early: bool
    final_state: Mapping[str, Any]
    window_results: tuple[PaperSoakWindowResult, ...]
    checkpoints: tuple[PaperSoakCheckpoint, ...]
    incidents: tuple[PaperSoakIncident, ...]
