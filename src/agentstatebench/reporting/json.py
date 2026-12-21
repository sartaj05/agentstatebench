"""JSON report serialization."""

from __future__ import annotations

import json
from pathlib import Path

from ..models import BenchmarkReport


def write_json_report(report: BenchmarkReport, path: str | Path) -> Path:
    report_path = Path(path)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("w", encoding="utf-8") as handle:
        json.dump(report.to_dict(), handle, indent=2)
        handle.write("\n")
    return report_path


def read_json_report(path: str | Path) -> dict:
    report_path = Path(path)
    with report_path.open(encoding="utf-8") as handle:
        return json.load(handle)

