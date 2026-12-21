"""Filesystem-backed benchmark report history."""

from __future__ import annotations

import re
from pathlib import Path

from ..models import BenchmarkReport
from .json import read_json_report, write_json_report


def _history_filename(report: BenchmarkReport) -> str:
    timestamp = re.sub(r"[^0-9A-Za-z]+", "", report.finished_at)
    return f"{timestamp}-{report.status}-{report.run_id}.json"


def save_history(
    report: BenchmarkReport,
    directory: str | Path,
    *,
    redact_memory_keys: tuple[str, ...] = (),
) -> Path:
    """Save a report in a directory, adding a numeric suffix on collision."""

    history_dir = Path(directory)
    history_dir.mkdir(parents=True, exist_ok=True)
    target = history_dir / _history_filename(report)
    suffix = 1
    while target.exists():
        target = history_dir / f"{target.stem}-{suffix}.json"
        suffix += 1
    return write_json_report(report, target, redact_memory_keys=redact_memory_keys)


def list_history(directory: str | Path) -> tuple[Path, ...]:
    """Return saved report paths from newest filename to oldest."""

    history_dir = Path(directory)
    if not history_dir.exists():
        return ()
    return tuple(sorted(history_dir.glob("*.json"), reverse=True))


def load_history(path: str | Path) -> dict:
    """Load one archived report."""

    return read_json_report(path)

