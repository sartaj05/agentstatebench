"""CSV rendering for scenario-level benchmark results."""

from __future__ import annotations

import csv as csvlib
import io
from pathlib import Path

from ..models import BenchmarkReport

_FIELDNAMES = (
    "run_id",
    "scenario_id",
    "description",
    "category",
    "tags",
    "passed",
    "differences",
    "issue_count",
    "source_latency_ms",
    "target_latency_ms",
    "source_token_count",
    "target_token_count",
)


def render_csv(data: dict) -> str:
    output = io.StringIO()
    writer = csvlib.DictWriter(output, fieldnames=_FIELDNAMES)
    writer.writeheader()
    for comparison in data.get("comparisons", []):
        writer.writerow(
            {
                "run_id": data.get("run_id", ""),
                "scenario_id": comparison.get("scenario_id", ""),
                "description": comparison.get("description") or "",
                "category": comparison.get("category", ""),
                "tags": ",".join(comparison.get("tags", [])),
                "passed": comparison.get("passed", False),
                "differences": "; ".join(comparison.get("differences", [])),
                "issue_count": len(comparison.get("issues", [])),
                "source_latency_ms": comparison.get("source", {}).get("latency_ms", ""),
                "target_latency_ms": comparison.get("target", {}).get("latency_ms", ""),
                "source_token_count": comparison.get("source", {}).get("token_count", ""),
                "target_token_count": comparison.get("target", {}).get("token_count", ""),
            }
        )
    return output.getvalue()


def write_csv_report(
    report: BenchmarkReport,
    path: str | Path,
    *,
    redact_memory_keys: tuple[str, ...] = (),
) -> Path:
    report_path = Path(path)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        render_csv(report.to_dict(redact_memory_keys=redact_memory_keys)),
        encoding="utf-8",
    )
    return report_path

