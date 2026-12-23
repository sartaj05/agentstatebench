from datetime import datetime, timedelta, timezone

from agentstatebench.models import BenchmarkReport


def test_report_serializes_elapsed_duration() -> None:
    started = datetime.now(timezone.utc)
    finished = started + timedelta(milliseconds=125)
    report = BenchmarkReport(
        project="duration",
        started_at=started.isoformat(),
        finished_at=finished.isoformat(),
        migration_components=(),
        comparisons=(),
    )

    assert report.duration_ms == 125.0
    assert report.to_dict()["duration_ms"] == 125.0


def test_report_duration_is_zero_for_synthetic_timestamps() -> None:
    report = BenchmarkReport(
        project="duration",
        started_at="start",
        finished_at="finish",
        migration_components=(),
        comparisons=(),
    )

    assert report.duration_ms == 0.0
