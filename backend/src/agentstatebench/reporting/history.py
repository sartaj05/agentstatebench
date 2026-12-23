"""Filesystem-backed benchmark report history."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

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


def _trend(values: Iterable[float]) -> dict[str, Any]:
    numbers = [float(value) for value in values]
    if not numbers:
        return {
            "count": 0,
            "first": None,
            "latest": None,
            "change": None,
            "minimum": None,
            "maximum": None,
        }
    first = numbers[0]
    latest = numbers[-1]
    return {
        "count": len(numbers),
        "first": first,
        "latest": latest,
        "change": latest - first,
        "minimum": min(numbers),
        "maximum": max(numbers),
    }


def _pass_rate(report: Mapping[str, Any]) -> float:
    value = report.get("pass_rate")
    if value is not None:
        return float(value)
    summary = report.get("summary", {})
    total = int(summary.get("total", 0))
    return 0.0 if total == 0 else int(summary.get("passed", 0)) / total


def _metric(report: Mapping[str, Any], key: str) -> float:
    metrics = report.get("metrics", {})
    return float(metrics.get(key, 0) or 0)


def summarize_trends(reports: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarize pass-rate and p95 latency movement over chronological reports.

    ``reports`` should be ordered from oldest to newest. The result is deliberately
    small and JSON-serializable so it can be embedded in CLI output or dashboards.
    """

    ordered = list(reports)
    return {
        "runs": len(ordered),
        "pass_rate": _trend(_pass_rate(report) for report in ordered),
        "latency_ms": {
            "source_p95": _trend(
                _metric(report, "source_p95_latency_ms") for report in ordered
            ),
            "target_p95": _trend(
                _metric(report, "target_p95_latency_ms") for report in ordered
            ),
        },
    }

