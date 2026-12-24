"""FastAPI service for running and inspecting AgentStateBench benchmarks."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path
from threading import Event, Lock, Thread
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import __version__
from .adapters.factory import available_adapters, build_adapter
from .adapters.validation import require_valid_adapter
from .config import BenchmarkConfig, load_config, select_scenarios
from .job_store import SQLiteJobStore
from .quality import evaluate_saved_quality_gate
from .report_store import SQLiteReportStore
from .reporting.csv import render_csv
from .reporting.history import summarize_trends
from .reporting.validation import validate_report
from .runner import BenchmarkRunner

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_CONFIG_PATH = _BACKEND_ROOT / "examples" / "local-benchmark.json"
_DEFAULT_JOB_DB_PATH = _BACKEND_ROOT / "reports" / "agentstatebench-jobs.sqlite3"
_DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)
_DEFAULT_JOB_RETENTION = 100
_DEFAULT_MAX_WORKERS = 2


class RunRequest(BaseModel):
    """Options accepted by the benchmark run endpoint."""

    config_path: str | None = None
    suite_id: str | None = None
    category: str | None = None
    scenario_ids: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    excluded_scenario_ids: list[str] = Field(default_factory=list)
    excluded_tags: list[str] = Field(default_factory=list)
    dry_run_migration: bool = False
    repeat: int = Field(default=1, ge=1)
    retries: int = Field(default=0, ge=0, le=3)
    isolate_scenarios: bool = False
    fail_fast: bool = False


class QualityGateRequest(BaseModel):
    """Thresholds used to evaluate one stored benchmark report."""

    run_id: str | None = None
    min_pass_rate: float | None = Field(default=None, ge=0, le=1)
    max_failures: int | None = Field(default=None, ge=0)
    fail_on_warning: bool = False
    category_thresholds: dict[str, float] = Field(default_factory=dict)


class WorkspaceRequest(BaseModel):
    """Workspace label used by the local dashboard session."""

    name: str = Field(min_length=1, max_length=100)
    project_id: str | None = None


class ProjectRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)
    config_path: str | None = None


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: str
    config_path: str | None = None
    created_at: float
    updated_at: float


class ProjectListResponse(BaseModel):
    active_project_id: str
    projects: list[ProjectResponse]


class ProfileRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    options: RunRequest


class ProfileResponse(BaseModel):
    id: str
    name: str
    options: RunRequest
    created_at: float
    updated_at: float


class ProfileListResponse(BaseModel):
    profiles: list[ProfileResponse]


class ScenarioConfigRequest(BaseModel):
    """Editable presentation metadata for one scenario."""

    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    enabled: bool | None = None


class ScenarioSuiteRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)
    scenario_ids: list[str] = Field(default_factory=list, min_length=1)


class ScenarioSuiteResponse(BaseModel):
    id: str
    name: str
    description: str
    scenario_ids: list[str]
    scenario_count: int
    categories: list[str]
    created_at: float
    updated_at: float


class ScenarioSuiteListResponse(BaseModel):
    suites: list[ScenarioSuiteResponse]


class ScheduleRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    request: RunRequest
    interval_seconds: int = Field(default=3600, ge=60, le=31_536_000)
    enabled: bool = True
    next_run_at: float | None = None


class ScheduleResponse(BaseModel):
    id: str
    name: str
    request: RunRequest
    interval_seconds: int
    enabled: bool
    next_run_at: float
    last_triggered_at: float | None = None
    last_job_id: str | None = None
    last_error: str | None = None
    created_at: float
    updated_at: float


class ScheduleListResponse(BaseModel):
    schedules: list[ScheduleResponse]


class WebhookRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    url: str = Field(min_length=8, max_length=500)
    events: list[str] = Field(default_factory=lambda: ["run.completed"])
    enabled: bool = True
    secret: str | None = Field(default=None, max_length=200)


class WebhookResponse(BaseModel):
    id: str
    name: str
    url: str
    events: list[str]
    enabled: bool
    has_secret: bool
    created_at: float
    updated_at: float


class WebhookListResponse(BaseModel):
    webhooks: list[WebhookResponse]
    delivery_enabled: bool


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    config_path: str
    latest_run_id: str | None = None
    uptime_seconds: float
    active_jobs: int
    job_count: int
    job_retention: int
    max_workers: int
    job_storage_enabled: bool
    report_storage_enabled: bool
    auth_enabled: bool
    report_count: int
    history_enabled: bool


class WorkspaceResponse(BaseModel):
    name: str
    project_id: str | None = None
    project: str | None = None
    config_path: str | None = None
    scenario_count: int | None = None


class ConfigResponse(BaseModel):
    path: str
    project: str
    schema_version: str
    migration_components: list[str]
    source_type: str
    target_type: str
    scenario_count: int


class ConfigRawResponse(BaseModel):
    path: str
    config: dict[str, Any]


class ConfigValidationRequest(BaseModel):
    config: dict[str, Any]


class ConfigValidationResponse(BaseModel):
    valid: bool
    errors: list[str]
    summary: dict[str, Any] | None = None


class ConfigSaveResponse(ConfigValidationResponse):
    path: str
    config: dict[str, Any]


class AdapterHealthResponse(BaseModel):
    status: str
    config_path: str
    registered_adapters: list[str]
    adapters: dict[str, dict[str, Any]]


class ScenarioResponse(BaseModel):
    id: str
    category: str
    description: str | None = None
    tags: list[str]
    enabled: bool | None = None
    suite_ids: list[str] = Field(default_factory=list)


class ScenarioConfigListResponse(BaseModel):
    scenarios: list[ScenarioResponse]


class ScenarioListResponse(BaseModel):
    project: str
    count: int
    scenarios: list[ScenarioResponse]


class RunJobResponse(BaseModel):
    job_id: str
    status: str
    progress: int
    current_scenario: str | None = None
    run_id: str | None = None
    report: dict[str, Any] | None = None
    error: str | None = None
    request: dict[str, Any] | None = None
    attempt: int = 1
    max_attempts: int = 1


class RunJobListResponse(BaseModel):
    count: int
    total: int
    limit: int
    offset: int
    has_more: bool
    jobs: list[RunJobResponse]


class RunSummaryResponse(BaseModel):
    run_id: str
    project: str
    status: str
    started_at: str
    finished_at: str
    duration_ms: float
    summary: dict[str, int]
    pass_rate: float
    source_p95_latency_ms: float
    target_p95_latency_ms: float


class RunListResponse(BaseModel):
    count: int
    total: int
    limit: int
    offset: int
    has_more: bool
    runs: list[RunSummaryResponse]


class HistoryResponse(BaseModel):
    count: int
    total: int
    limit: int
    offset: int
    has_more: bool
    entries: list[RunSummaryResponse]
    trends: dict[str, Any]


class ApiErrorResponse(BaseModel):
    error: str
    message: str
    detail: Any | None = None
    details: Any | None = None
    request_id: str | None = None


@dataclass
class RunJob:
    """State for one background benchmark run."""

    job_id: str
    status: str = "queued"
    progress: int = 0
    current_scenario: str | None = None
    report: dict[str, Any] | None = None
    error: str | None = None
    request: dict[str, Any] | None = None
    attempt: int = 1
    max_attempts: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "status": self.status,
            "progress": self.progress,
            "current_scenario": self.current_scenario,
            "run_id": self.report.get("run_id") if self.report else None,
            "report": self.report,
            "error": self.error,
            "request": self.request,
            "attempt": self.attempt,
            "max_attempts": self.max_attempts,
        }


class RunCancelled(Exception):
    """Raised inside a worker when the user cancels a benchmark job."""


@dataclass
class ApiState:
    """In-memory state for one local API process."""

    config_path: Path
    reports: dict[str, dict[str, Any]] = field(default_factory=dict)
    report_order: list[str] = field(default_factory=list)
    jobs: dict[str, RunJob] = field(default_factory=dict)
    workspace_name: str = ""
    projects: dict[str, dict[str, Any]] = field(default_factory=dict)
    active_project_id: str = "default"
    profiles: dict[str, dict[str, Any]] = field(default_factory=dict)
    suites: dict[str, dict[str, Any]] = field(default_factory=dict)
    schedules: dict[str, dict[str, Any]] = field(default_factory=dict)
    webhooks: dict[str, dict[str, Any]] = field(default_factory=dict)
    history_dir: Path | None = None
    settings_path: Path | None = None
    scenario_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)
    job_retention: int = _DEFAULT_JOB_RETENTION
    max_workers: int = _DEFAULT_MAX_WORKERS
    job_store: SQLiteJobStore | None = None
    report_store: SQLiteReportStore | None = None
    started_monotonic: float = field(default_factory=time.monotonic)
    lock: Lock = field(default_factory=Lock)
    executor: ThreadPoolExecutor = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.max_workers = max(1, self.max_workers)
        self.executor = ThreadPoolExecutor(
            max_workers=self.max_workers,
            thread_name_prefix="agentstatebench-worker",
        )
        if self.report_store is not None:
            for report in self.report_store.list_reports():
                run_id = str(report["run_id"])
                self.reports[run_id] = report
                self.report_order.append(run_id)
        if self.job_store is not None:
            for data in self.job_store.list_jobs():
                status = data["status"]
                error = data.get("error")
                if status in {"queued", "running"}:
                    status = "failed"
                    error = "API restarted before the job completed."
                job = RunJob(
                    job_id=data["job_id"],
                    status=status,
                    progress=data["progress"],
                    current_scenario=data.get("current_scenario"),
                    report=data.get("report"),
                    error=error,
                    request=data.get("request"),
                    attempt=data.get("attempt", 1),
                    max_attempts=data.get("max_attempts", 1),
                )
                self.jobs[job.job_id] = job
                if status != data["status"]:
                    self.job_store.save(job.to_dict())

    def remember(self, report: dict[str, Any]) -> None:
        run_id = str(report["run_id"])
        with self.lock:
            self.reports[run_id] = report
            self.report_order = [item for item in self.report_order if item != run_id]
            self.report_order.append(run_id)
            if self.report_store is not None:
                self.report_store.save(report)
            if self.history_dir is not None:
                self.history_dir.mkdir(parents=True, exist_ok=True)
                timestamp = re.sub(r"[^0-9A-Za-z]+", "", str(report.get("finished_at", "run")))
                filename = f"{timestamp}-{report.get('status', 'unknown')}-{run_id}.json"
                path = self.history_dir / filename
                path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    def latest(self) -> dict[str, Any] | None:
        with self.lock:
            if not self.report_order:
                return None
            return self.reports[self.report_order[-1]]

    def list_reports(self, limit: int) -> list[dict[str, Any]]:
        with self.lock:
            reports = [self.reports[run_id] for run_id in reversed(self.report_order)]
        return reports[:limit]

    def remove_report(self, run_id: str, purge_archive: bool = False) -> tuple[bool, bool]:
        with self.lock:
            removed_from_memory = self.reports.pop(run_id, None) is not None
            self.report_order = [item for item in self.report_order if item != run_id]

        removed_from_history = False
        if purge_archive and self.report_store is not None:
            removed_from_history = self.report_store.delete(run_id)
        if purge_archive and self.history_dir is not None and self.history_dir.exists():
            for path in self.history_dir.glob("*.json"):
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    continue
                if isinstance(data, dict) and data.get("run_id") == run_id:
                    try:
                        path.unlink()
                    except OSError:
                        continue
                    removed_from_history = True
        return removed_from_memory, removed_from_history

    def add_job(self, job: RunJob) -> None:
        with self.lock:
            self.jobs[job.job_id] = job
            if self.job_store is not None:
                self.job_store.save(job.to_dict())
            if len(self.jobs) <= self.job_retention:
                return
            for job_id, retained_job in list(self.jobs.items()):
                if retained_job.status in {"queued", "running"}:
                    continue
                del self.jobs[job_id]
                if self.job_store is not None:
                    self.job_store.delete(job_id)
                if len(self.jobs) <= self.job_retention:
                    break

    def submit_job(self, worker) -> None:
        self.executor.submit(worker)

    def update_job(self, job_id: str, **changes: Any) -> RunJob | None:
        with self.lock:
            job = self.jobs.get(job_id)
            if job is None:
                return None
            for key, value in changes.items():
                setattr(job, key, value)
            if self.job_store is not None:
                self.job_store.save(job.to_dict())
            return job

    def get_job(self, job_id: str) -> RunJob | None:
        with self.lock:
            return self.jobs.get(job_id)

    def list_jobs(self, limit: int) -> list[RunJob]:
        with self.lock:
            return list(reversed(list(self.jobs.values())))[:limit]

    def cancel_job(self, job_id: str) -> RunJob | None:
        with self.lock:
            job = self.jobs.get(job_id)
            if job is not None and job.status in {"queued", "running"}:
                job.status = "cancelled"
                if self.job_store is not None:
                    self.job_store.save(job.to_dict())
            return job

    def archived_reports(self) -> list[dict[str, Any]]:
        if self.history_dir is None or not self.history_dir.exists():
            return []
        reports: list[dict[str, Any]] = []
        for path in sorted(self.history_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(data, dict) and data.get("run_id"):
                reports.append(data)
        return reports

    def load_settings(self) -> None:
        if self.settings_path is None or not self.settings_path.exists():
            return
        try:
            data = json.loads(self.settings_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(data, dict):
            return
        workspace_name = data.get("workspace_name")
        if isinstance(workspace_name, str):
            self.workspace_name = workspace_name
        projects = data.get("projects")
        if isinstance(projects, dict):
            self.projects = {
                str(key): value for key, value in projects.items() if isinstance(value, dict)
            }
        active_project_id = data.get("active_project_id")
        if isinstance(active_project_id, str):
            self.active_project_id = active_project_id
        profiles = data.get("profiles")
        if isinstance(profiles, dict):
            self.profiles = {
                str(key): value for key, value in profiles.items() if isinstance(value, dict)
            }
        suites = data.get("suites")
        if isinstance(suites, dict):
            self.suites = {
                str(key): value for key, value in suites.items() if isinstance(value, dict)
            }
        schedules = data.get("schedules")
        if isinstance(schedules, dict):
            self.schedules = {
                str(key): value for key, value in schedules.items() if isinstance(value, dict)
            }
        webhooks = data.get("webhooks")
        if isinstance(webhooks, dict):
            self.webhooks = {
                str(key): value for key, value in webhooks.items() if isinstance(value, dict)
            }
        overrides = data.get("scenario_overrides")
        if isinstance(overrides, dict):
            self.scenario_overrides = {
                str(key): value for key, value in overrides.items() if isinstance(value, dict)
            }

    def save_settings(self) -> None:
        if self.settings_path is None:
            return
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "workspace_name": self.workspace_name,
            "projects": self.projects,
            "active_project_id": self.active_project_id,
            "profiles": self.profiles,
            "suites": self.suites,
            "schedules": self.schedules,
            "webhooks": self.webhooks,
            "scenario_overrides": self.scenario_overrides,
        }
        self.settings_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _config_path(value: str | None, state: ApiState) -> Path:
    if value is None:
        return state.config_path
    requested = Path(value)
    if requested.is_absolute():
        return requested
    return (_BACKEND_ROOT / requested).resolve()


def _load_requested_config(value: str | None, state: ApiState):
    path = _config_path(value, state)
    try:
        return path, load_config(path)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _default_project(state: ApiState) -> dict[str, Any]:
    try:
        benchmark_config = load_config(state.config_path)
        name = benchmark_config.project
    except (FileNotFoundError, ValueError):
        name = "AgentStateBench project"
    now = time.time()
    return {
        "id": "default",
        "name": state.workspace_name or name,
        "description": "Default local benchmark project",
        "config_path": str(state.config_path),
        "created_at": now,
        "updated_at": now,
    }


def _project_records(state: ApiState) -> list[dict[str, Any]]:
    return list(state.projects.values()) or [_default_project(state)]


def _scenario_data(scenario, *, suite_ids: list[str] | None = None) -> dict[str, Any]:
    data = {
        "id": scenario.id,
        "category": scenario.category.value,
        "description": scenario.description,
        "tags": list(scenario.tags),
    }
    if suite_ids is not None:
        data["suite_ids"] = suite_ids
    return data


def _suite_data(suite: dict[str, Any], scenarios: tuple[Any, ...]) -> dict[str, Any]:
    scenario_ids = list(suite.get("scenario_ids", []))
    by_id = {scenario.id: scenario for scenario in scenarios}
    categories = sorted({by_id[item].category.value for item in scenario_ids if item in by_id})
    return {
        "id": str(suite["id"]),
        "name": str(suite.get("name", suite["id"])),
        "description": str(suite.get("description", "")),
        "scenario_ids": scenario_ids,
        "scenario_count": len([item for item in scenario_ids if item in by_id]),
        "categories": categories,
        "created_at": float(suite.get("created_at", 0)),
        "updated_at": float(suite.get("updated_at", 0)),
    }


def _validate_suite_scenarios(requested_ids: list[str], scenarios: tuple[Any, ...]) -> list[str]:
    unique_ids = list(dict.fromkeys(requested_ids))
    available_ids = {scenario.id for scenario in scenarios}
    missing = sorted(set(unique_ids) - available_ids)
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown scenario id(s): {', '.join(missing)}",
        )
    if not unique_ids:
        raise HTTPException(status_code=400, detail="A suite must contain at least one scenario")
    return unique_ids


def _schedule_data(schedule: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(schedule["id"]),
        "name": str(schedule.get("name", schedule["id"])),
        "request": dict(schedule.get("request", {})),
        "interval_seconds": int(schedule.get("interval_seconds", 3600)),
        "enabled": bool(schedule.get("enabled", True)),
        "next_run_at": float(schedule.get("next_run_at", time.time())),
        "last_triggered_at": schedule.get("last_triggered_at"),
        "last_job_id": schedule.get("last_job_id"),
        "last_error": schedule.get("last_error"),
        "created_at": float(schedule.get("created_at", 0)),
        "updated_at": float(schedule.get("updated_at", 0)),
    }


_WEBHOOK_EVENTS = frozenset({"run.completed", "run.failed", "run.cancelled"})


def _webhook_data(webhook: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(webhook["id"]),
        "name": str(webhook.get("name", webhook["id"])),
        "url": str(webhook.get("url", "")),
        "events": list(webhook.get("events", [])),
        "enabled": bool(webhook.get("enabled", True)),
        "has_secret": bool(webhook.get("secret")),
        "created_at": float(webhook.get("created_at", 0)),
        "updated_at": float(webhook.get("updated_at", 0)),
    }


def _validated_webhook(request: WebhookRequest) -> dict[str, Any]:
    name = request.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Webhook name cannot be empty")

    url = request.url.strip()
    parsed_url = urlparse(url)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        raise HTTPException(
            status_code=400,
            detail="Webhook URL must be an absolute http or https URL",
        )

    events = list(dict.fromkeys(event.strip() for event in request.events if event.strip()))
    unsupported = sorted(set(events) - _WEBHOOK_EVENTS)
    if unsupported:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported webhook event(s): {', '.join(unsupported)}",
        )
    if not events:
        raise HTTPException(
            status_code=400,
            detail="A webhook must subscribe to at least one event",
        )

    return {
        "name": name,
        "url": url,
        "events": events,
        "enabled": request.enabled,
        "secret": request.secret.strip() if request.secret and request.secret.strip() else None,
    }


def _effective_scenarios(benchmark_config, state: ApiState):
    return tuple(
        replace(
            scenario,
            description=state.scenario_overrides.get(scenario.id, {}).get(
                "description", scenario.description
            ),
            tags=tuple(state.scenario_overrides.get(scenario.id, {}).get("tags", scenario.tags)),
        )
        for scenario in benchmark_config.scenarios
        if state.scenario_overrides.get(scenario.id, {}).get("enabled", True)
    )


def _run_summary(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "run_id": report["run_id"],
        "project": report["project"],
        "status": report["status"],
        "started_at": report["started_at"],
        "finished_at": report["finished_at"],
        "duration_ms": report["duration_ms"],
        "summary": report["summary"],
        "pass_rate": report["pass_rate"],
        "source_p95_latency_ms": report.get("metrics", {}).get("source_p95_latency_ms", 0),
        "target_p95_latency_ms": report.get("metrics", {}).get("target_p95_latency_ms", 0),
    }


def _prepare_run(request: RunRequest, state: ApiState):
    path, benchmark_config = _load_requested_config(request.config_path, state)
    configured_scenarios = _effective_scenarios(benchmark_config, state)
    suite_scenario_ids: tuple[str, ...] = ()
    if request.suite_id:
        suite = state.suites.get(request.suite_id)
        if suite is None:
            raise HTTPException(status_code=404, detail=f"Unknown suite id: {request.suite_id}")
        suite_scenario_ids = tuple(suite.get("scenario_ids", []))
        if request.scenario_ids:
            requested_ids = set(request.scenario_ids)
            suite_scenario_ids = tuple(item for item in suite_scenario_ids if item in requested_ids)
            if not suite_scenario_ids:
                raise HTTPException(
                    status_code=400,
                    detail="Scenario ids do not overlap with the selected suite",
                )
    try:
        selected = select_scenarios(
            configured_scenarios,
            category=request.category,
            scenario_ids=suite_scenario_ids or tuple(request.scenario_ids),
            tags=tuple(request.tags),
            exclude_scenario_ids=tuple(request.excluded_scenario_ids),
            exclude_tags=tuple(request.excluded_tags),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return path, benchmark_config, selected


def _execute_run(request, path, benchmark_config, selected, *, on_scenario=None):
    source = build_adapter(benchmark_config.source, name="source")
    target = build_adapter(benchmark_config.target, name="target")
    report = BenchmarkRunner(
        source,
        target,
        selected,
        project=benchmark_config.project,
        migration_components=benchmark_config.migration_components,
        on_scenario=on_scenario,
        apply_migration=not request.dry_run_migration,
        dry_run=request.dry_run_migration,
        repeat=request.repeat,
        isolate_scenarios=request.isolate_scenarios,
        fail_fast=request.fail_fast,
    ).run()
    report_data = report.to_dict()
    report_data["config_path"] = str(path)
    return report_data


def _cors_origins() -> list[str]:
    configured = os.getenv("AGENTSTATEBENCH_CORS_ORIGINS")
    if configured:
        return [origin.strip() for origin in configured.split(",") if origin.strip()]
    return list(_DEFAULT_CORS_ORIGINS)


def create_app(
    config_path: str | Path | None = None,
    history_dir: str | Path | None = None,
    job_retention: int | None = None,
    max_workers: int | None = None,
    job_store_path: str | Path | None = None,
    report_store_path: str | Path | None = None,
) -> FastAPI:
    """Create an API application using the supplied default benchmark config."""

    configured_path = config_path or os.getenv("AGENTSTATEBENCH_CONFIG")
    configured_history = history_dir or os.getenv("AGENTSTATEBENCH_HISTORY_DIR")
    configured_settings = os.getenv("AGENTSTATEBENCH_SETTINGS_PATH")
    configured_job_db = job_store_path or os.getenv(
        "AGENTSTATEBENCH_JOB_DB", str(_DEFAULT_JOB_DB_PATH)
    )
    configured_report_db = report_store_path or os.getenv("AGENTSTATEBENCH_REPORT_DB")
    configured_api_key = os.getenv("AGENTSTATEBENCH_API_KEY")
    configured_job_retention = job_retention
    if configured_job_retention is None:
        try:
            configured_job_retention = int(
                os.getenv("AGENTSTATEBENCH_JOB_RETENTION", str(_DEFAULT_JOB_RETENTION))
            )
        except ValueError:
            configured_job_retention = _DEFAULT_JOB_RETENTION
    configured_job_retention = max(1, configured_job_retention)
    configured_max_workers = max_workers
    if configured_max_workers is None:
        try:
            configured_max_workers = int(
                os.getenv("AGENTSTATEBENCH_MAX_WORKERS", str(_DEFAULT_MAX_WORKERS))
            )
        except ValueError:
            configured_max_workers = _DEFAULT_MAX_WORKERS
    configured_max_workers = max(1, configured_max_workers)
    state = ApiState(
        Path(configured_path) if configured_path else _DEFAULT_CONFIG_PATH,
        history_dir=Path(configured_history) if configured_history else None,
        settings_path=Path(configured_settings) if configured_settings else None,
        job_retention=configured_job_retention,
        max_workers=configured_max_workers,
        job_store=SQLiteJobStore(configured_job_db),
        report_store=(
            SQLiteReportStore(configured_report_db) if configured_report_db else None
        ),
    )
    state.load_settings()
    app = FastAPI(
        title="AgentStateBench API",
        description="Local benchmark execution and report inspection API.",
        version=__version__,
    )
    app.state.agentstatebench = state

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.middleware("http")
    async def api_key_middleware(request: Request, call_next):
        protected_path = request.url.path.startswith("/api/") and request.url.path != "/api/health"
        if configured_api_key and protected_path and request.method != "OPTIONS":
            presented_key = request.headers.get("X-API-Key", "")
            if not presented_key or not secrets.compare_digest(
                presented_key, configured_api_key
            ):
                request_id = getattr(request.state, "request_id", uuid4().hex)
                return JSONResponse(
                    status_code=401,
                    content={
                        "error": "authentication_required",
                        "message": "A valid X-API-Key header is required.",
                        "detail": "A valid X-API-Key header is required.",
                        "details": None,
                        "request_id": request_id,
                    },
                    headers={"X-Request-ID": request_id},
                )
        return await call_next(request)

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        detail = jsonable_encoder(exc.detail)
        message = detail if isinstance(detail, str) else "The request could not be completed."
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "http_error",
                "message": message,
                "detail": detail,
                "details": detail if not isinstance(detail, str) else None,
                "request_id": getattr(request.state, "request_id", None),
            },
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = jsonable_encoder(exc.errors())
        return JSONResponse(
            status_code=422,
            content={
                "error": "validation_error",
                "message": "Request validation failed.",
                "detail": details,
                "details": details,
                "request_id": getattr(request.state, "request_id", None),
            },
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get(
        "/api/health",
        response_model=HealthResponse,
        responses={400: {"model": ApiErrorResponse}, 422: {"model": ApiErrorResponse}},
    )
    def health() -> HealthResponse:
        latest = state.latest()
        with state.lock:
            active_jobs = sum(job.status in {"queued", "running"} for job in state.jobs.values())
            report_count = len(state.reports)
        return {
            "status": "ok",
            "service": "agentstatebench-api",
            "version": __version__,
            "config_path": str(state.config_path),
            "latest_run_id": latest["run_id"] if latest else None,
            "uptime_seconds": round(time.monotonic() - state.started_monotonic, 3),
            "active_jobs": active_jobs,
            "job_count": len(state.jobs),
            "job_retention": state.job_retention,
            "max_workers": state.max_workers,
            "job_storage_enabled": state.job_store is not None,
            "report_storage_enabled": state.report_store is not None,
            "auth_enabled": bool(configured_api_key),
            "report_count": report_count,
            "history_enabled": state.history_dir is not None,
        }

    @app.get("/api/workspace", response_model=WorkspaceResponse)
    def workspace() -> WorkspaceResponse:
        _, benchmark_config = _load_requested_config(None, state)
        return {
            "name": state.workspace_name or benchmark_config.project,
            "project_id": state.active_project_id,
            "project": benchmark_config.project,
            "config_path": str(state.config_path),
            "scenario_count": len(benchmark_config.scenarios),
        }

    @app.put(
        "/api/workspace",
        response_model=WorkspaceResponse,
        response_model_exclude_none=True,
    )
    def update_workspace(request: WorkspaceRequest) -> WorkspaceResponse:
        if request.project_id is not None and request.project_id not in {
            project["id"] for project in _project_records(state)
        }:
            raise HTTPException(status_code=404, detail=f"Unknown project id: {request.project_id}")
        state.workspace_name = request.name.strip()
        if request.project_id is not None:
            state.active_project_id = request.project_id
        state.save_settings()
        result: dict[str, Any] = {"name": state.workspace_name}
        if request.project_id is not None:
            result["project_id"] = state.active_project_id
        return result

    @app.get("/api/projects", response_model=ProjectListResponse)
    def list_projects() -> ProjectListResponse:
        projects = _project_records(state)
        active_project_id = state.active_project_id
        if active_project_id not in {project["id"] for project in projects}:
            active_project_id = projects[0]["id"]
        return {"active_project_id": active_project_id, "projects": projects}

    @app.post("/api/projects", response_model=ProjectResponse, status_code=201)
    def create_project(request: ProjectRequest) -> ProjectResponse:
        base_id = re.sub(r"[^a-z0-9]+", "-", request.name.lower()).strip("-") or "project"
        project_id = base_id
        while project_id in state.projects or project_id == "default":
            project_id = f"{base_id}-{uuid4().hex[:6]}"
        now = time.time()
        project = {
            "id": project_id,
            "name": request.name.strip(),
            "description": request.description.strip(),
            "config_path": request.config_path,
            "created_at": now,
            "updated_at": now,
        }
        state.projects[project_id] = project
        state.active_project_id = project_id
        state.save_settings()
        return project

    @app.get("/api/projects/{project_id}", response_model=ProjectResponse)
    def get_project(project_id: str) -> ProjectResponse:
        project = state.projects.get(project_id)
        if project is None and project_id == "default" and not state.projects:
            project = _default_project(state)
        if project is None:
            raise HTTPException(status_code=404, detail=f"Unknown project id: {project_id}")
        return project

    @app.put("/api/projects/{project_id}", response_model=ProjectResponse)
    def update_project(project_id: str, request: ProjectRequest) -> ProjectResponse:
        project = state.projects.get(project_id)
        if project is None and project_id == "default" and not state.projects:
            project = _default_project(state)
            state.projects[project_id] = project
        if project is None:
            raise HTTPException(status_code=404, detail=f"Unknown project id: {project_id}")
        project.update(
            name=request.name.strip(),
            description=request.description.strip(),
            config_path=request.config_path,
            updated_at=time.time(),
        )
        state.save_settings()
        return project

    @app.delete("/api/projects/{project_id}")
    def delete_project(project_id: str) -> dict[str, Any]:
        if project_id == "default":
            raise HTTPException(status_code=409, detail="The default project cannot be deleted")
        if state.projects.pop(project_id, None) is None:
            raise HTTPException(status_code=404, detail=f"Unknown project id: {project_id}")
        if state.active_project_id == project_id:
            state.active_project_id = "default"
        state.save_settings()
        return {"deleted": True, "project_id": project_id}

    @app.get("/api/profiles", response_model=ProfileListResponse)
    def list_profiles() -> ProfileListResponse:
        return {"profiles": list(state.profiles.values())}

    @app.post("/api/profiles", response_model=ProfileResponse, status_code=201)
    def create_profile(request: ProfileRequest) -> ProfileResponse:
        base_id = re.sub(r"[^a-z0-9]+", "-", request.name.lower()).strip("-") or "profile"
        profile_id = base_id
        while profile_id in state.profiles:
            profile_id = f"{base_id}-{uuid4().hex[:6]}"
        now = time.time()
        profile = {
            "id": profile_id,
            "name": request.name.strip(),
            "options": request.options.model_dump(),
            "created_at": now,
            "updated_at": now,
        }
        state.profiles[profile_id] = profile
        state.save_settings()
        return profile

    @app.get("/api/profiles/{profile_id}", response_model=ProfileResponse)
    def get_profile(profile_id: str) -> ProfileResponse:
        profile = state.profiles.get(profile_id)
        if profile is None:
            raise HTTPException(status_code=404, detail=f"Unknown profile id: {profile_id}")
        return profile

    @app.put("/api/profiles/{profile_id}", response_model=ProfileResponse)
    def update_profile(profile_id: str, request: ProfileRequest) -> ProfileResponse:
        profile = state.profiles.get(profile_id)
        if profile is None:
            raise HTTPException(status_code=404, detail=f"Unknown profile id: {profile_id}")
        profile.update(
            name=request.name.strip(),
            options=request.options.model_dump(),
            updated_at=time.time(),
        )
        state.save_settings()
        return profile

    @app.delete("/api/profiles/{profile_id}")
    def delete_profile(profile_id: str) -> dict[str, Any]:
        if state.profiles.pop(profile_id, None) is None:
            raise HTTPException(status_code=404, detail=f"Unknown profile id: {profile_id}")
        state.save_settings()
        return {"deleted": True, "profile_id": profile_id}

    @app.get("/api/config", response_model=ConfigResponse)
    def config() -> ConfigResponse:
        path, benchmark_config = _load_requested_config(None, state)
        return {
            "path": str(path),
            "project": benchmark_config.project,
            "schema_version": benchmark_config.schema_version,
            "migration_components": list(benchmark_config.migration_components),
            "source_type": benchmark_config.source.get("type", "mock"),
            "target_type": benchmark_config.target.get("type", "mock"),
            "scenario_count": len(benchmark_config.scenarios),
        }

    @app.get("/api/config/raw", response_model=ConfigRawResponse)
    def raw_config() -> ConfigRawResponse:
        path = _config_path(None, state)
        try:
            config_data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not isinstance(config_data, dict):
            raise HTTPException(
                status_code=400,
                detail="Benchmark config must contain a JSON object",
            )
        return {"path": str(path), "config": config_data}

    @app.post("/api/config/validate", response_model=ConfigValidationResponse)
    def validate_config(request: ConfigValidationRequest) -> ConfigValidationResponse:
        try:
            config = BenchmarkConfig.from_dict(request.config)
        except (TypeError, ValueError) as exc:
            return {"valid": False, "errors": [str(exc)]}
        return {
            "valid": True,
            "errors": [],
            "summary": {
                "project": config.project,
                "schema_version": config.schema_version,
                "scenario_count": len(config.scenarios),
            },
        }

    @app.put("/api/config", response_model=ConfigSaveResponse)
    def save_config(request: ConfigValidationRequest) -> ConfigSaveResponse:
        try:
            config = BenchmarkConfig.from_dict(request.config)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid benchmark config: {exc}") from exc

        path = _config_path(None, state)
        if str(path) == "-":
            raise HTTPException(
                status_code=400,
                detail="Cannot save a configuration read from stdin",
            )
        temporary_path = path.with_name(f".{path.name}.tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path.write_text(
                json.dumps(request.config, indent=2) + "\n",
                encoding="utf-8",
            )
            temporary_path.replace(path)
        except OSError as exc:
            raise HTTPException(
                status_code=500,
                detail=f"Could not save benchmark config: {exc}",
            ) from exc
        finally:
            if temporary_path.exists():
                temporary_path.unlink()

        return {
            "valid": True,
            "errors": [],
            "summary": {
                "project": config.project,
                "schema_version": config.schema_version,
                "scenario_count": len(config.scenarios),
            },
            "path": str(path),
            "config": request.config,
        }

    @app.get("/api/adapters/health", response_model=AdapterHealthResponse)
    def adapter_health() -> AdapterHealthResponse:
        path, benchmark_config = _load_requested_config(None, state)
        adapters: dict[str, Any] = {}
        overall_healthy = True
        adapter_configs = (("source", benchmark_config.source), ("target", benchmark_config.target))
        for label, adapter_config in adapter_configs:
            adapter = None
            try:
                adapter = build_adapter(adapter_config, name=label)
                require_valid_adapter(adapter)
                snapshot = adapter.export_state()
                adapters[label] = {
                    "status": "healthy",
                    "name": adapter.name,
                    "type": adapter_config.get("type", "mock"),
                    "memories": len(snapshot.memories),
                    "permissions": len(snapshot.permissions),
                    "tools": len(snapshot.tools),
                    "fingerprint": snapshot.fingerprint(),
                }
            except Exception as exc:
                overall_healthy = False
                adapters[label] = {
                    "status": "unhealthy",
                    "type": adapter_config.get("type", "mock"),
                    "error": f"{type(exc).__name__}: {exc}",
                }
            finally:
                close = getattr(adapter, "close", None)
                if callable(close):
                    close()
        return {
            "status": "healthy" if overall_healthy else "degraded",
            "config_path": str(path),
            "registered_adapters": list(available_adapters()),
            "adapters": adapters,
        }

    @app.get("/api/suites", response_model=ScenarioSuiteListResponse)
    def list_suites() -> ScenarioSuiteListResponse:
        _, benchmark_config = _load_requested_config(None, state)
        return {
            "suites": [
                _suite_data(suite, benchmark_config.scenarios)
                for suite in state.suites.values()
            ]
        }

    @app.post("/api/suites", response_model=ScenarioSuiteResponse, status_code=201)
    def create_suite(request: ScenarioSuiteRequest) -> dict[str, Any]:
        _, benchmark_config = _load_requested_config(None, state)
        scenario_ids = _validate_suite_scenarios(request.scenario_ids, benchmark_config.scenarios)
        now = time.time()
        suite = {
            "id": f"suite-{uuid4().hex[:10]}",
            "name": request.name.strip(),
            "description": request.description.strip(),
            "scenario_ids": scenario_ids,
            "created_at": now,
            "updated_at": now,
        }
        state.suites[suite["id"]] = suite
        state.save_settings()
        return _suite_data(suite, benchmark_config.scenarios)

    @app.put("/api/suites/{suite_id}", response_model=ScenarioSuiteResponse)
    def update_suite(suite_id: str, request: ScenarioSuiteRequest) -> dict[str, Any]:
        _, benchmark_config = _load_requested_config(None, state)
        suite = state.suites.get(suite_id)
        if suite is None:
            raise HTTPException(status_code=404, detail=f"Unknown suite id: {suite_id}")
        suite.update(
            {
                "name": request.name.strip(),
                "description": request.description.strip(),
                "scenario_ids": _validate_suite_scenarios(
                    request.scenario_ids, benchmark_config.scenarios
                ),
                "updated_at": time.time(),
            }
        )
        state.save_settings()
        return _suite_data(suite, benchmark_config.scenarios)

    @app.delete("/api/suites/{suite_id}", status_code=204)
    def delete_suite(suite_id: str) -> Response:
        if suite_id not in state.suites:
            raise HTTPException(status_code=404, detail=f"Unknown suite id: {suite_id}")
        del state.suites[suite_id]
        state.save_settings()
        return Response(status_code=204)

    @app.get("/api/scenario-config", response_model=ScenarioConfigListResponse)
    def scenario_config() -> ScenarioConfigListResponse:
        _, benchmark_config = _load_requested_config(None, state)
        configured = []
        for scenario in benchmark_config.scenarios:
            suite_ids = [
                suite_id
                for suite_id, suite in state.suites.items()
                if scenario.id in suite.get("scenario_ids", [])
            ]
            item = _scenario_data(scenario, suite_ids=suite_ids)
            override = state.scenario_overrides.get(scenario.id, {})
            item["description"] = override.get("description", scenario.description)
            item["tags"] = list(override.get("tags", scenario.tags))
            item["enabled"] = override.get("enabled", True)
            configured.append(item)
        return {"scenarios": configured}

    @app.put("/api/scenario-config/{scenario_id}", response_model=ScenarioResponse)
    def update_scenario_config(
        scenario_id: str,
        request: ScenarioConfigRequest,
    ) -> dict[str, Any]:
        _, benchmark_config = _load_requested_config(None, state)
        if scenario_id not in {scenario.id for scenario in benchmark_config.scenarios}:
            raise HTTPException(status_code=404, detail=f"Unknown scenario id: {scenario_id}")
        current_override = state.scenario_overrides.get(scenario_id, {})
        state.scenario_overrides[scenario_id] = {
            "description": request.description.strip() if request.description else None,
            "tags": sorted({tag.strip() for tag in request.tags if tag.strip()}),
            "enabled": request.enabled
            if request.enabled is not None
            else current_override.get("enabled", True),
        }
        state.save_settings()
        scenario = next(
            item for item in benchmark_config.scenarios if item.id == scenario_id
        )
        override = state.scenario_overrides[scenario_id]
        scenario = replace(
            scenario,
            description=override.get("description", scenario.description),
            tags=tuple(override.get("tags", scenario.tags)),
        )
        result = _scenario_data(
            scenario,
            suite_ids=[
                suite_id
                for suite_id, suite in state.suites.items()
                if scenario.id in suite.get("scenario_ids", [])
            ],
        )
        result["enabled"] = state.scenario_overrides[scenario_id]["enabled"]
        return result

    @app.get("/api/scenarios", response_model=ScenarioListResponse)
    def scenarios(
        category: str | None = None,
        tags: list[str] | None = Query(default=None),
    ) -> dict[str, Any]:
        _, benchmark_config = _load_requested_config(None, state)
        configured_scenarios = _effective_scenarios(benchmark_config, state)
        try:
            selected = select_scenarios(
                configured_scenarios,
                category=category,
                tags=tuple(tags or ()),
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "project": benchmark_config.project,
            "count": len(selected),
            "scenarios": [
                _scenario_data(
                    scenario,
                    suite_ids=[
                        suite_id
                        for suite_id, suite in state.suites.items()
                        if scenario.id in suite.get("scenario_ids", [])
                    ],
                )
                for scenario in selected
            ],
        }

    @app.post("/api/runs")
    def run_benchmark(request: RunRequest) -> dict[str, Any]:
        path, benchmark_config, selected = _prepare_run(request, state)
        try:
            report_data = _execute_run(request, path, benchmark_config, selected)
        except (ValueError, OSError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        state.remember(report_data)
        return report_data

    @app.post("/api/runs/jobs", status_code=202, response_model=RunJobResponse)
    def start_run_job(request: RunRequest) -> dict[str, Any]:
        path, benchmark_config, selected = _prepare_run(request, state)
        job = RunJob(
            job_id=uuid4().hex,
            request=request.model_dump(),
            max_attempts=request.retries + 1,
        )
        state.add_job(job)

        def worker() -> None:
            total = max(len(selected) * request.repeat, 1)
            for attempt in range(1, job.max_attempts + 1):
                current_job = state.get_job(job.job_id)
                if current_job is None or current_job.status == "cancelled":
                    return
                state.update_job(
                    job.job_id,
                    status="running",
                    attempt=attempt,
                    progress=0,
                    current_scenario="Starting attempt",
                    error=None,
                )
                completed = 0

                def on_scenario(scenario, _comparison) -> None:
                    nonlocal completed
                    current_job = state.get_job(job.job_id)
                    if current_job is None or current_job.status == "cancelled":
                        raise RunCancelled()
                    completed += 1
                    state.update_job(
                        job.job_id,
                        progress=min(round(completed / total * 100), 99),
                        current_scenario=scenario.id,
                    )

                try:
                    report_data = _execute_run(
                        request,
                        path,
                        benchmark_config,
                        selected,
                        on_scenario=on_scenario,
                    )
                    state.remember(report_data)
                    state.update_job(
                        job.job_id,
                        status="completed",
                        progress=100,
                        current_scenario=None,
                        report=report_data,
                    )
                    return
                except RunCancelled:
                    state.update_job(job.job_id, status="cancelled", current_scenario=None)
                    return
                except Exception as exc:  # pragma: no cover - exercised through failure responses
                    if attempt < job.max_attempts:
                        state.update_job(
                            job.job_id,
                            status="retrying",
                            current_scenario=None,
                            error=(
                                f"{type(exc).__name__}: {exc}; "
                                f"retrying attempt {attempt + 1}"
                            ),
                        )
                        continue
                    state.update_job(
                        job.job_id,
                        status="failed",
                        current_scenario=None,
                        error=f"{type(exc).__name__}: {exc}",
                    )

        state.submit_job(worker)
        return job.to_dict()

    @app.post(
        "/api/profiles/{profile_id}/run",
        status_code=202,
        response_model=RunJobResponse,
    )
    def run_profile(profile_id: str) -> dict[str, Any]:
        profile = state.profiles.get(profile_id)
        if profile is None:
            raise HTTPException(status_code=404, detail=f"Unknown profile id: {profile_id}")
        try:
            request = RunRequest.model_validate(profile["options"])
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return start_run_job(request)

    @app.get("/api/schedules", response_model=ScheduleListResponse)
    def list_schedules() -> ScheduleListResponse:
        return {"schedules": [_schedule_data(item) for item in state.schedules.values()]}

    @app.post("/api/schedules", response_model=ScheduleResponse, status_code=201)
    def create_schedule(request: ScheduleRequest) -> dict[str, Any]:
        _prepare_run(request.request, state)
        now = time.time()
        schedule = {
            "id": f"schedule-{uuid4().hex[:10]}",
            "name": request.name.strip(),
            "request": request.request.model_dump(),
            "interval_seconds": request.interval_seconds,
            "enabled": request.enabled,
            "next_run_at": request.next_run_at or now + request.interval_seconds,
            "last_triggered_at": None,
            "last_job_id": None,
            "last_error": None,
            "created_at": now,
            "updated_at": now,
        }
        state.schedules[schedule["id"]] = schedule
        state.save_settings()
        return _schedule_data(schedule)

    @app.put("/api/schedules/{schedule_id}", response_model=ScheduleResponse)
    def update_schedule(schedule_id: str, request: ScheduleRequest) -> dict[str, Any]:
        schedule = state.schedules.get(schedule_id)
        if schedule is None:
            raise HTTPException(status_code=404, detail=f"Unknown schedule id: {schedule_id}")
        _prepare_run(request.request, state)
        schedule.update(
            {
                "name": request.name.strip(),
                "request": request.request.model_dump(),
                "interval_seconds": request.interval_seconds,
                "enabled": request.enabled,
                "next_run_at": request.next_run_at
                if request.next_run_at is not None
                else schedule.get("next_run_at", time.time()),
                "updated_at": time.time(),
                "last_error": None,
            }
        )
        state.save_settings()
        return _schedule_data(schedule)

    @app.post(
        "/api/schedules/{schedule_id}/trigger",
        status_code=202,
        response_model=RunJobResponse,
    )
    def trigger_schedule(schedule_id: str) -> dict[str, Any]:
        schedule = state.schedules.get(schedule_id)
        if schedule is None:
            raise HTTPException(status_code=404, detail=f"Unknown schedule id: {schedule_id}")
        try:
            request = RunRequest.model_validate(schedule["request"])
            job = start_run_job(request)
        except (HTTPException, ValueError) as exc:
            schedule["last_error"] = str(exc.detail if isinstance(exc, HTTPException) else exc)
            schedule["updated_at"] = time.time()
            state.save_settings()
            raise
        now = time.time()
        schedule.update(
            {
                "last_triggered_at": now,
                "last_job_id": job["job_id"],
                "last_error": None,
                "next_run_at": now + schedule["interval_seconds"],
                "updated_at": now,
            }
        )
        state.save_settings()
        return job

    @app.delete("/api/schedules/{schedule_id}", status_code=204)
    def delete_schedule(schedule_id: str) -> Response:
        if schedule_id not in state.schedules:
            raise HTTPException(status_code=404, detail=f"Unknown schedule id: {schedule_id}")
        del state.schedules[schedule_id]
        state.save_settings()
        return Response(status_code=204)

    @app.get("/api/webhooks", response_model=WebhookListResponse)
    def list_webhooks() -> WebhookListResponse:
        return {
            "webhooks": [_webhook_data(item) for item in state.webhooks.values()],
            "delivery_enabled": False,
        }

    @app.post("/api/webhooks", response_model=WebhookResponse, status_code=201)
    def create_webhook(request: WebhookRequest) -> dict[str, Any]:
        webhook = _validated_webhook(request)
        now = time.time()
        webhook.update(
            {
                "id": f"webhook-{uuid4().hex[:10]}",
                "created_at": now,
                "updated_at": now,
            }
        )
        state.webhooks[webhook["id"]] = webhook
        state.save_settings()
        return _webhook_data(webhook)

    @app.put("/api/webhooks/{webhook_id}", response_model=WebhookResponse)
    def update_webhook(webhook_id: str, request: WebhookRequest) -> dict[str, Any]:
        webhook = state.webhooks.get(webhook_id)
        if webhook is None:
            raise HTTPException(status_code=404, detail=f"Unknown webhook id: {webhook_id}")
        validated = _validated_webhook(request)
        if request.secret is None:
            validated["secret"] = webhook.get("secret")
        validated.update(
            {
                "id": webhook_id,
                "created_at": webhook.get("created_at", time.time()),
                "updated_at": time.time(),
            }
        )
        state.webhooks[webhook_id] = validated
        state.save_settings()
        return _webhook_data(validated)

    @app.delete("/api/webhooks/{webhook_id}", status_code=204)
    def delete_webhook(webhook_id: str) -> Response:
        if webhook_id not in state.webhooks:
            raise HTTPException(status_code=404, detail=f"Unknown webhook id: {webhook_id}")
        del state.webhooks[webhook_id]
        state.save_settings()
        return Response(status_code=204)

    @app.post("/api/runs/jobs/{job_id}/cancel", response_model=RunJobResponse)
    def cancel_run_job(job_id: str) -> RunJobResponse:
        job = state.cancel_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"Unknown run job: {job_id}")
        return job.to_dict()

    @app.post("/api/runs/jobs/{job_id}/retry", status_code=202, response_model=RunJobResponse)
    def retry_run_job(job_id: str) -> dict[str, Any]:
        job = state.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"Unknown run job: {job_id}")
        if job.status in {"queued", "running", "retrying"}:
            raise HTTPException(status_code=409, detail="Run job is already active")
        if not job.request:
            raise HTTPException(status_code=400, detail="Run job has no stored request to retry")
        try:
            request = RunRequest.model_validate(job.request)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return start_run_job(request)

    @app.get("/api/runs/jobs/{job_id}/events")
    async def stream_run_job(job_id: str) -> StreamingResponse:
        if state.get_job(job_id) is None:
            raise HTTPException(status_code=404, detail=f"Unknown run job: {job_id}")

        async def event_stream():
            last_payload = ""
            while True:
                job = state.get_job(job_id)
                if job is None:
                    return
                payload = json.dumps(job.to_dict(), separators=(",", ":"))
                if payload != last_payload:
                    yield f"data: {payload}\n\n"
                    last_payload = payload
                if job.status in {"completed", "failed", "cancelled"}:
                    return
                await asyncio.sleep(0.15)

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/runs/jobs", response_model=RunJobListResponse)
    def list_run_jobs(
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> RunJobListResponse:
        jobs = state.list_jobs(limit + offset)[offset:]
        with state.lock:
            total = len(state.jobs)
        return {
            "count": len(jobs),
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": offset + len(jobs) < total,
            "jobs": [job.to_dict() for job in jobs],
        }

    @app.get("/api/runs", response_model=RunListResponse)
    def list_runs(
        limit: int = Query(default=10, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> RunListResponse:
        reports = state.list_reports(limit + offset)[offset:]
        with state.lock:
            total = len(state.report_order)
        return {
            "count": len(reports),
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": offset + len(reports) < total,
            "runs": [_run_summary(report) for report in reports],
        }

    @app.get("/api/history", response_model=HistoryResponse)
    def history(
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> HistoryResponse:
        known_reports = {report["run_id"]: report for report in state.archived_reports()}
        known_reports.update({report["run_id"]: report for report in state.list_reports(100)})
        all_reports = sorted(
            known_reports.values(), key=lambda report: report.get("finished_at", "")
        )
        end = len(all_reports) - offset if offset else len(all_reports)
        start = max(0, end - limit)
        reports = all_reports[start:end]
        return {
            "count": len(reports),
            "total": len(all_reports),
            "limit": limit,
            "offset": offset,
            "has_more": start > 0,
            "entries": [_run_summary(report) for report in reports],
            "trends": summarize_trends(reports),
        }

    @app.post("/api/quality-gate")
    def quality_gate(request: QualityGateRequest) -> dict[str, Any]:
        report = state.latest() if request.run_id is None else state.reports.get(request.run_id)
        if report is None:
            raise HTTPException(status_code=404, detail="No matching benchmark report is available")
        try:
            passed, reasons = evaluate_saved_quality_gate(
                report,
                min_pass_rate=request.min_pass_rate,
                max_failures=request.max_failures,
                fail_on_warning=request.fail_on_warning,
                category_thresholds=request.category_thresholds,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "run_id": report["run_id"],
            "passed": passed,
            "reasons": list(reasons),
            "category_thresholds": request.category_thresholds,
        }

    @app.post("/api/reports/validate")
    def validate_report_endpoint(report: dict[str, Any]) -> dict[str, Any]:
        errors = validate_report(report)
        return {"valid": not errors, "errors": list(errors), "run_id": report.get("run_id")}

    @app.get("/api/runs/latest")
    def latest_run() -> dict[str, Any]:
        report = state.latest()
        if report is None:
            raise HTTPException(status_code=404, detail="No benchmark runs are available")
        return report

    @app.get("/api/runs/{run_id}/export")
    def export_run(run_id: str, format: str = Query(default="csv")) -> Response:
        with state.lock:
            report = state.reports.get(run_id)
        if report is None:
            report = next(
                (item for item in state.archived_reports() if item["run_id"] == run_id), None
            )
        if report is None:
            raise HTTPException(status_code=404, detail=f"Unknown run id: {run_id}")
        if format == "json":
            return Response(
                content=json.dumps(report, indent=2),
                media_type="application/json",
                headers={"Content-Disposition": f'attachment; filename="{run_id}.json"'},
            )
        if format != "csv":
            raise HTTPException(status_code=400, detail="Supported export formats: csv, json")
        return Response(
            content=render_csv(report),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{run_id}.csv"'},
        )

    @app.get("/api/runs/jobs/{job_id}", response_model=RunJobResponse)
    def get_run_job(job_id: str) -> RunJobResponse:
        job = state.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"Unknown run job: {job_id}")
        return job.to_dict()

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str) -> dict[str, Any]:
        with state.lock:
            report = state.reports.get(run_id)
        if report is None:
            raise HTTPException(status_code=404, detail=f"Unknown run id: {run_id}")
        return report

    @app.delete("/api/runs/{run_id}")
    def delete_run(run_id: str, purge: bool = Query(default=False)) -> dict[str, Any]:
        removed_from_memory, removed_from_history = state.remove_report(run_id, purge_archive=purge)
        if not removed_from_memory and not removed_from_history:
            raise HTTPException(status_code=404, detail=f"Unknown run id: {run_id}")
        return {
            "run_id": run_id,
            "deleted": True,
            "removed_from_memory": removed_from_memory,
            "removed_from_history": removed_from_history,
            "purged": purge,
        }

    schedule_stop = Event()

    def schedule_loop() -> None:
        while not schedule_stop.wait(1.0):
            now = time.time()
            for schedule in list(state.schedules.values()):
                if not schedule.get("enabled", True) or schedule.get("next_run_at", now + 1) > now:
                    continue
                try:
                    request = RunRequest.model_validate(schedule["request"])
                    job = start_run_job(request)
                    schedule.update(
                        {
                            "last_triggered_at": now,
                            "last_job_id": job["job_id"],
                            "last_error": None,
                            "next_run_at": now + schedule["interval_seconds"],
                            "updated_at": now,
                        }
                    )
                except Exception as exc:  # pragma: no cover - scheduler failures are persisted
                    schedule.update(
                        {
                            "last_error": f"{type(exc).__name__}: {exc}",
                            "next_run_at": now + schedule.get("interval_seconds", 3600),
                            "updated_at": now,
                        }
                    )
                state.save_settings()

    scheduler = Thread(
        target=schedule_loop,
        name="agentstatebench-scheduler",
        daemon=True,
    )
    scheduler.start()
    app.state.schedule_stop = schedule_stop
    app.state.scheduler = scheduler
    app.router.add_event_handler("shutdown", schedule_stop.set)

    return app


app = create_app()


def main() -> None:
    """Run the local API server through the ``agentstatebench-api`` command."""

    parser = argparse.ArgumentParser(description="Run the AgentStateBench FastAPI server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--config", help="default benchmark config path")
    args = parser.parse_args()

    import uvicorn

    server_app = create_app(args.config) if args.config else app
    uvicorn.run(server_app, host=args.host, port=args.port)
