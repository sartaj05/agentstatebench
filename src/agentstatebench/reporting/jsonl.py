"""JSON Lines report serialization."""

from __future__ import annotations

import json
from pathlib import Path

from ..models import BenchmarkReport


def report_records(
    report: BenchmarkReport,
    *,
    redact_memory_keys: tuple[str, ...] = (),
) -> tuple[dict, ...]:
    data = report.to_dict(redact_memory_keys=redact_memory_keys)
    return records_from_dict(data)


def records_from_dict(data: dict) -> tuple[dict, ...]:
    summary = {
        key: value
        for key, value in data.items()
        if key not in {"comparisons"}
    }
    records = [{"record_type": "summary", **summary}]
    records.extend(
        {"record_type": "comparison", "run_id": data.get("run_id"), **comparison}
        for comparison in data["comparisons"]
    )
    return tuple(records)


def write_jsonl_report(
    report: BenchmarkReport,
    path: str | Path,
    *,
    redact_memory_keys: tuple[str, ...] = (),
) -> Path:
    report_path = Path(path)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("w", encoding="utf-8") as handle:
        for record in report_records(report, redact_memory_keys=redact_memory_keys):
            handle.write(json.dumps(record, separators=(",", ":")))
            handle.write("\n")
    return report_path

