"""Tests for the local FastAPI service."""

import time
from pathlib import Path

from fastapi.testclient import TestClient

from agentstatebench.api import ApiState, RunJob, create_app


def test_health_reports_service_metadata() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "agentstatebench-api"
    assert response.json()["uptime_seconds"] >= 0
    assert response.json()["active_jobs"] == 0
    assert response.json()["job_retention"] == 100
    assert response.json()["max_workers"] == 2
    assert response.json()["job_storage_enabled"] is True
    assert response.json()["report_storage_enabled"] is False


def test_api_uses_configured_worker_pool_limit() -> None:
    client = TestClient(create_app("examples/local-benchmark.json", max_workers=3))

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["max_workers"] == 3
    assert client.app.state.agentstatebench.executor._max_workers == 3


def test_job_state_survives_api_restart_with_sqlite(tmp_path) -> None:
    database = tmp_path / "jobs.sqlite3"
    client = TestClient(
        create_app("examples/local-benchmark.json", job_store_path=database)
    )
    job = client.post("/api/runs/jobs", json={"scenario_ids": ["memory-recall"]}).json()
    current = job
    for _ in range(50):
        if current["status"] == "completed":
            break
        time.sleep(0.01)
        current = client.get(f"/api/runs/jobs/{job['job_id']}").json()

    restarted = TestClient(
        create_app("examples/local-benchmark.json", job_store_path=database)
    )
    persisted = restarted.get("/api/runs/jobs").json()

    assert current["status"] == "completed"
    assert persisted["total"] == 1
    assert persisted["jobs"][0]["job_id"] == job["job_id"]
    assert persisted["jobs"][0]["status"] == "completed"


def test_report_state_survives_api_restart_with_sqlite(tmp_path) -> None:
    database = tmp_path / "reports.sqlite3"
    client = TestClient(
        create_app("examples/local-benchmark.json", report_store_path=database)
    )
    report = client.post("/api/runs", json={"scenario_ids": ["memory-recall"]}).json()

    restarted = TestClient(
        create_app("examples/local-benchmark.json", report_store_path=database)
    )

    assert restarted.get("/api/health").json()["report_storage_enabled"] is True
    assert restarted.get("/api/runs/latest").json()["run_id"] == report["run_id"]
    assert restarted.get("/api/runs").json()["runs"][0]["run_id"] == report["run_id"]


def test_openapi_exposes_typed_core_response_models() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    schema = client.get("/openapi.json").json()
    definitions = schema["components"]["schemas"]

    assert "HealthResponse" in definitions
    assert "RunJobResponse" in definitions
    assert "RunListResponse" in definitions
    assert schema["paths"]["/api/runs/jobs"]["get"]["responses"]["200"]["content"]


def test_api_errors_use_standard_envelope_and_request_id() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    response = client.post(
        "/api/runs",
        json={"scenario_ids": ["missing-scenario"]},
        headers={"X-Request-ID": "interview-request-1"},
    )

    assert response.status_code == 400
    assert response.headers["X-Request-ID"] == "interview-request-1"
    assert response.json()["error"] == "http_error"
    assert response.json()["message"]
    assert response.json()["request_id"] == "interview-request-1"


def test_validation_errors_use_standard_envelope() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    response = client.put("/api/workspace", json={})

    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"
    assert response.json()["details"]


def test_api_key_authentication_protects_api_routes_but_keeps_health_open(monkeypatch) -> None:
    monkeypatch.setenv("AGENTSTATEBENCH_API_KEY", "interview-secret")
    client = TestClient(create_app("examples/local-benchmark.json"))

    health = client.get("/api/health")
    blocked = client.get("/api/config")
    allowed = client.get("/api/config", headers={"X-API-Key": "interview-secret"})

    assert health.status_code == 200
    assert health.json()["auth_enabled"] is True
    assert blocked.status_code == 401
    assert blocked.json()["error"] == "authentication_required"
    assert allowed.status_code == 200


def test_run_job_events_stream_server_sent_events() -> None:
    app = create_app("examples/local-benchmark.json")
    app.state.agentstatebench.add_job(RunJob("sse-job", status="completed", progress=100))
    client = TestClient(app)

    with client.stream("GET", "/api/runs/jobs/sse-job/events") as response:
        body = "".join(response.iter_text())

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "data:" in body
    assert '"status":"completed"' in body


def test_config_and_scenarios_expose_active_benchmark() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    config_response = client.get("/api/config")
    scenarios_response = client.get("/api/scenarios")

    assert config_response.status_code == 200
    assert config_response.json()["project"] == "AgentStateBench local demo"
    assert config_response.json()["scenario_count"] == 4
    assert scenarios_response.json()["count"] == 4
    assert scenarios_response.json()["scenarios"][0]["id"] == "memory-recall"


def test_adapter_health_reports_source_and_target() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    response = client.get("/api/adapters/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["adapters"]["source"]["status"] == "healthy"
    assert payload["adapters"]["target"]["status"] == "healthy"


def test_workspace_label_can_be_read_and_updated() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    initial = client.get("/api/workspace")
    updated = client.put("/api/workspace", json={"name": "Interview workspace"})

    assert initial.status_code == 200
    assert initial.json()["project"] == "AgentStateBench local demo"
    assert updated.json() == {"name": "Interview workspace"}
    assert client.get("/api/workspace").json()["name"] == "Interview workspace"


def test_project_crud_and_workspace_selection() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    initial = client.get("/api/projects")
    created = client.post(
        "/api/projects",
        json={"name": "Interview project", "description": "Demo workspace"},
    )
    selected = client.put(
        "/api/workspace",
        json={"name": "Interview workspace", "project_id": created.json()["id"]},
    )
    fetched = client.get(f"/api/projects/{created.json()['id']}")
    updated = client.put(
        f"/api/projects/{created.json()['id']}",
        json={"name": "Updated project", "description": "Updated description"},
    )
    deleted = client.delete(f"/api/projects/{created.json()['id']}")

    assert initial.status_code == 200
    assert initial.json()["projects"][0]["id"] == "default"
    assert created.status_code == 201
    assert selected.json()["project_id"] == created.json()["id"]
    assert fetched.json()["name"] == "Interview project"
    assert updated.json()["name"] == "Updated project"
    assert deleted.json() == {"deleted": True, "project_id": created.json()["id"]}


def test_saved_profile_crud_and_run() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))
    options = {"category": "memory", "repeat": 1, "fail_fast": True}

    created = client.post(
        "/api/profiles", json={"name": "Memory smoke", "options": options}
    )
    listed = client.get("/api/profiles")
    fetched = client.get(f"/api/profiles/{created.json()['id']}")
    run = client.post(f"/api/profiles/{created.json()['id']}/run")
    updated = client.put(
        f"/api/profiles/{created.json()['id']}",
        json={"name": "Memory regression", "options": {"category": "memory"}},
    )
    deleted = client.delete(f"/api/profiles/{created.json()['id']}")

    assert created.status_code == 201
    assert listed.json()["profiles"][0]["name"] == "Memory smoke"
    assert fetched.json()["options"]["category"] == "memory"
    assert run.status_code == 202
    assert updated.json()["name"] == "Memory regression"
    assert deleted.json()["deleted"] is True


def test_config_editor_can_validate_raw_json() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    raw = client.get("/api/config/raw")
    valid = client.post("/api/config/validate", json={"config": raw.json()["config"]})
    invalid = client.post("/api/config/validate", json={"config": {"project": "broken"}})

    assert raw.status_code == 200
    assert valid.json()["valid"] is True
    assert valid.json()["summary"]["scenario_count"] == 4
    assert invalid.json()["valid"] is False
    assert invalid.json()["errors"]


def test_config_editor_can_save_and_apply_valid_json(tmp_path) -> None:
    config_path = tmp_path / "benchmark.json"
    source = Path("examples/local-benchmark.json").read_text(encoding="utf-8")
    config_path.write_text(source, encoding="utf-8")
    client = TestClient(create_app(config_path))
    config = client.get("/api/config/raw").json()["config"]
    config["project"] = "Saved config project"

    saved = client.put("/api/config", json={"config": config})

    assert saved.status_code == 200
    assert saved.json()["valid"] is True
    assert saved.json()["summary"]["project"] == "Saved config project"
    assert client.get("/api/config").json()["project"] == "Saved config project"
    assert client.get("/api/config/raw").json()["config"]["project"] == (
        "Saved config project"
    )


def test_config_editor_does_not_overwrite_invalid_json(tmp_path) -> None:
    config_path = tmp_path / "benchmark.json"
    source = Path("examples/local-benchmark.json").read_text(encoding="utf-8")
    config_path.write_text(source, encoding="utf-8")
    client = TestClient(create_app(config_path))

    response = client.put("/api/config", json={"config": {"project": "broken"}})

    assert response.status_code == 400
    assert client.get("/api/config").json()["project"] == "AgentStateBench local demo"


def test_history_can_archive_reports_and_reload_them(tmp_path) -> None:
    history_dir = tmp_path / "history"
    client = TestClient(create_app("examples/local-benchmark.json", history_dir=history_dir))
    report = client.post("/api/runs", json={"scenario_ids": ["memory-recall"]}).json()

    assert list(history_dir.glob("*.json"))
    restarted = TestClient(create_app("examples/local-benchmark.json", history_dir=history_dir))
    payload = restarted.get("/api/history").json()

    assert payload["entries"][0]["run_id"] == report["run_id"]


def test_report_can_be_removed_from_session_or_purged(tmp_path) -> None:
    history_dir = tmp_path / "history"
    client = TestClient(create_app("examples/local-benchmark.json", history_dir=history_dir))
    report = client.post("/api/runs", json={"scenario_ids": ["memory-recall"]}).json()

    removed = client.delete(f"/api/runs/{report['run_id']}")
    assert removed.status_code == 200
    assert removed.json()["removed_from_memory"] is True
    assert removed.json()["removed_from_history"] is False
    assert client.get(f"/api/runs/{report['run_id']}").status_code == 404
    assert client.get("/api/history").json()["total"] == 1

    purged = client.delete(f"/api/runs/{report['run_id']}", params={"purge": "true"})
    assert purged.status_code == 200
    assert purged.json()["removed_from_history"] is True
    assert client.get("/api/history").json()["total"] == 0


def test_scenario_config_metadata_can_be_updated() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    response = client.put(
        "/api/scenario-config/memory-recall",
        json={"description": "Verify migrated favorite color", "tags": ["memory", "smoke"]},
    )

    assert response.status_code == 200
    assert response.json()["description"] == "Verify migrated favorite color"
    assert response.json()["tags"] == ["memory", "smoke"]
    assert client.get("/api/scenario-config").json()["scenarios"][0]["description"] == (
        "Verify migrated favorite color"
    )


def test_scenario_suites_group_scenarios_and_can_drive_runs() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    created = client.post(
        "/api/suites",
        json={
            "name": "Core smoke",
            "description": "Fast migration smoke checks",
            "scenario_ids": ["memory-recall", "behavior-echo"],
        },
    )

    assert created.status_code == 201
    suite = created.json()
    assert suite["scenario_count"] == 2
    assert suite["categories"] == ["behavior", "memory"]
    assert client.get("/api/suites").json()["suites"][0]["id"] == suite["id"]
    assert suite["id"] in client.get("/api/scenarios").json()["scenarios"][0]["suite_ids"]

    report = client.post("/api/runs", json={"suite_id": suite["id"]})

    assert report.status_code == 200
    assert {item["scenario_id"] for item in report.json()["comparisons"]} == {
        "memory-recall",
        "behavior-echo",
    }

    updated = client.put(
        f"/api/suites/{suite['id']}",
        json={"name": "Core smoke v2", "scenario_ids": ["memory-recall"]},
    )
    assert updated.status_code == 200
    assert updated.json()["scenario_count"] == 1

    deleted = client.delete(f"/api/suites/{suite['id']}")
    assert deleted.status_code == 204
    assert client.get("/api/suites").json()["suites"] == []


def test_scenario_suite_rejects_unknown_scenarios() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    response = client.post(
        "/api/suites",
        json={"name": "Invalid", "scenario_ids": ["missing-scenario"]},
    )

    assert response.status_code == 400
    assert "Unknown scenario" in response.json()["detail"]


def test_schedules_persist_and_trigger_benchmark_jobs(tmp_path) -> None:
    settings_path = tmp_path / "settings.json"
    app = create_app("examples/local-benchmark.json")
    app.state.agentstatebench.settings_path = settings_path
    client = TestClient(app)

    created = client.post(
        "/api/schedules",
        json={
            "name": "Nightly memory check",
            "interval_seconds": 3600,
            "request": {"scenario_ids": ["memory-recall"]},
        },
    )

    assert created.status_code == 201
    schedule = created.json()
    assert schedule["name"] == "Nightly memory check"
    assert schedule["request"]["scenario_ids"] == ["memory-recall"]
    assert schedule["next_run_at"] > time.time()
    assert settings_path.exists()

    triggered = client.post(f"/api/schedules/{schedule['id']}/trigger")
    assert triggered.status_code == 202
    assert triggered.json()["job_id"] == client.get("/api/schedules").json()["schedules"][0][
        "last_job_id"
    ]

    restarted = create_app("examples/local-benchmark.json")
    restarted.state.agentstatebench.settings_path = settings_path
    restarted.state.agentstatebench.load_settings()
    assert restarted.state.agentstatebench.schedules[schedule["id"]]["name"] == (
        "Nightly memory check"
    )

    deleted = client.delete(f"/api/schedules/{schedule['id']}")
    assert deleted.status_code == 204


def test_schedule_rejects_invalid_run_request() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    response = client.post(
        "/api/schedules",
        json={"name": "Invalid", "request": {"scenario_ids": ["missing-scenario"]}},
    )

    assert response.status_code == 400
    assert "Unknown scenario" in response.json()["detail"]


def test_webhook_registry_supports_crud_and_persists_without_exposing_secret(tmp_path) -> None:
    settings_path = tmp_path / "settings.json"
    app = create_app("examples/local-benchmark.json")
    app.state.agentstatebench.settings_path = settings_path
    client = TestClient(app)

    created = client.post(
        "/api/webhooks",
        json={
            "name": "Release notifications",
            "url": "https://hooks.example.test/agentstatebench",
            "events": ["run.completed", "run.completed", "run.failed"],
            "secret": "local-signing-secret",
        },
    )

    assert created.status_code == 201
    webhook = created.json()
    assert webhook["name"] == "Release notifications"
    assert webhook["events"] == ["run.completed", "run.failed"]
    assert webhook["has_secret"] is True
    assert "secret" not in webhook
    assert client.get("/api/webhooks").json()["delivery_enabled"] is False
    assert settings_path.exists()

    restarted = create_app("examples/local-benchmark.json")
    restarted.state.agentstatebench.settings_path = settings_path
    restarted.state.agentstatebench.load_settings()
    restarted_client = TestClient(restarted)
    assert restarted_client.get("/api/webhooks").json()["webhooks"][0]["id"] == webhook["id"]

    updated = client.put(
        f"/api/webhooks/{webhook['id']}",
        json={
            "name": "Release and failure notifications",
            "url": "https://hooks.example.test/agentstatebench-v2",
            "events": ["run.cancelled"],
            "enabled": False,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["enabled"] is False
    assert updated.json()["has_secret"] is True

    deleted = client.delete(f"/api/webhooks/{webhook['id']}")
    assert deleted.status_code == 204
    assert client.get("/api/webhooks").json()["webhooks"] == []


def test_webhook_registry_rejects_invalid_urls_and_events() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    invalid_url = client.post(
        "/api/webhooks",
        json={"name": "Invalid URL", "url": "ftp://hooks.example.test/path"},
    )
    assert invalid_url.status_code == 400
    assert "http or https" in invalid_url.json()["detail"]

    invalid_event = client.post(
        "/api/webhooks",
        json={
            "name": "Invalid event",
            "url": "https://hooks.example.test/path",
            "events": ["report.deleted"],
        },
    )
    assert invalid_event.status_code == 400
    assert "Unsupported webhook event" in invalid_event.json()["detail"]

    empty_events = client.post(
        "/api/webhooks",
        json={
            "name": "Empty events",
            "url": "https://hooks.example.test/path",
            "events": [],
        },
    )
    assert empty_events.status_code == 400
    assert "at least one event" in empty_events.json()["detail"]


def test_workspace_and_scenario_settings_survive_api_restart(tmp_path) -> None:
    settings_path = tmp_path / "settings.json"
    client = TestClient(create_app("examples/local-benchmark.json"))
    client.app.state.agentstatebench.settings_path = settings_path
    client.put("/api/workspace", json={"name": "Persistent workspace"})
    client.put(
        "/api/scenario-config/memory-recall",
        json={"description": "Persistent description", "tags": ["smoke"]},
    )

    restarted = create_app("examples/local-benchmark.json")
    restarted.state.agentstatebench.settings_path = settings_path
    restarted.state.agentstatebench.load_settings()
    restarted_client = TestClient(restarted)

    assert restarted_client.get("/api/workspace").json()["name"] == "Persistent workspace"
    assert restarted_client.get("/api/scenario-config").json()["scenarios"][0]["description"] == (
        "Persistent description"
    )


def test_report_can_be_exported_as_csv() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))
    report = client.post("/api/runs", json={"scenario_ids": ["memory-recall"]}).json()

    response = client.get(f"/api/runs/{report['run_id']}/export", params={"format": "csv"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "scenario_id" in response.text


def test_report_validation_endpoint_accepts_runner_report() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))
    report = client.post("/api/runs", json={"scenario_ids": ["memory-recall"]}).json()

    response = client.post("/api/reports/validate", json=report)

    assert response.status_code == 200
    assert response.json()["valid"] is True
    assert response.json()["errors"] == []


def test_run_job_can_be_cancelled() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))
    job = client.post("/api/runs/jobs", json={"repeat": 20}).json()

    response = client.post(f"/api/runs/jobs/{job['job_id']}/cancel")

    assert response.status_code == 200
    assert response.json()["status"] in {"cancelled", "completed", "running"}


def test_run_job_exposes_retry_attempts_and_can_be_retried() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))
    job = client.post(
        "/api/runs/jobs",
        json={"scenario_ids": ["memory-recall"], "retries": 2},
    ).json()

    assert job["max_attempts"] == 3
    assert job["request"]["retries"] == 2
    current = job
    for _ in range(50):
        if current["status"] == "completed":
            break
        time.sleep(0.01)
        current = client.get(f"/api/runs/jobs/{job['job_id']}").json()

    retried = client.post(f"/api/runs/jobs/{job['job_id']}/retry")

    assert current["status"] == "completed"
    assert retried.status_code == 202
    assert retried.json()["job_id"] != job["job_id"]


def test_run_jobs_can_be_listed() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))
    job = client.post("/api/runs/jobs", json={"scenario_ids": ["memory-recall"]}).json()

    response = client.get("/api/runs/jobs")

    assert response.status_code == 200
    assert response.json()["count"] >= 1
    assert response.json()["jobs"][0]["job_id"] == job["job_id"]


def test_job_history_evicts_old_terminal_jobs() -> None:
    state = ApiState(Path("examples/local-benchmark.json"), job_retention=2)

    state.add_job(RunJob("first", status="completed"))
    state.add_job(RunJob("second", status="failed"))
    state.add_job(RunJob("third", status="cancelled"))

    assert list(state.jobs) == ["second", "third"]


def test_scenario_can_be_disabled_from_future_runs() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    response = client.put(
        "/api/scenario-config/memory-recall",
        json={"enabled": False, "description": "Disabled for this session", "tags": []},
    )

    assert response.status_code == 200
    assert response.json()["enabled"] is False
    configured = client.get("/api/scenario-config").json()["scenarios"]
    assert next(item for item in configured if item["id"] == "memory-recall")["enabled"] is False
    assert client.get("/api/scenarios").json()["count"] == 3


def test_scenarios_support_category_filters() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    response = client.get("/api/scenarios", params={"category": "memory"})

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["scenarios"]] == ["memory-recall"]


def test_run_endpoint_returns_and_stores_report() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    response = client.post(
        "/api/runs",
        json={"scenario_ids": ["memory-recall"]},
    )

    assert response.status_code == 200
    report = response.json()
    assert report["status"] == "passed"
    assert report["summary"] == {"total": 1, "passed": 1, "failed": 0}
    run_id = report["run_id"]

    latest = client.get("/api/runs/latest")
    listed = client.get("/api/runs")
    fetched = client.get(f"/api/runs/{run_id}")

    assert latest.json()["run_id"] == run_id
    assert listed.json()["runs"][0]["run_id"] == run_id
    assert fetched.json()["run_id"] == run_id


def test_run_and_history_lists_support_offset_pagination() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))
    client.post("/api/runs", json={"scenario_ids": ["memory-recall"]})
    client.post("/api/runs", json={"scenario_ids": ["behavior-echo"]})

    runs = client.get("/api/runs", params={"limit": 1, "offset": 1}).json()
    history = client.get("/api/history", params={"limit": 1, "offset": 1}).json()

    assert runs["count"] == 1
    assert runs["total"] == 2
    assert runs["offset"] == 1
    assert runs["has_more"] is False
    assert history["count"] == 1
    assert history["total"] == 2
    assert history["offset"] == 1


def test_run_endpoint_rejects_unknown_scenario() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    response = client.post(
        "/api/runs",
        json={"scenario_ids": ["does-not-exist"]},
    )

    assert response.status_code == 400
    assert "Unknown scenario" in response.json()["detail"]


def test_background_run_job_reports_progress_and_result() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))

    response = client.post(
        "/api/runs/jobs",
        json={"scenario_ids": ["memory-recall"]},
    )

    assert response.status_code == 202
    job_id = response.json()["job_id"]
    job = response.json()
    for _ in range(50):
        if job["status"] == "completed":
            break
        time.sleep(0.01)
        job = client.get(f"/api/runs/jobs/{job_id}").json()

    assert job["status"] == "completed"
    assert job["progress"] == 100
    assert job["report"]["summary"] == {"total": 1, "passed": 1, "failed": 0}


def test_history_returns_entries_and_trends() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))
    client.post("/api/runs", json={"scenario_ids": ["memory-recall"]})
    client.post("/api/runs", json={"scenario_ids": ["behavior-echo"]})

    response = client.get("/api/history")

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["entries"]) == 2
    assert payload["trends"]["runs"] == 2
    assert payload["trends"]["pass_rate"]["latest"] == 1.0


def test_quality_gate_evaluates_latest_report() -> None:
    client = TestClient(create_app("examples/local-benchmark.json"))
    report = client.post("/api/runs", json={"scenario_ids": ["memory-recall"]}).json()

    response = client.post(
        "/api/quality-gate",
        json={
            "run_id": report["run_id"],
            "min_pass_rate": 1.0,
            "max_failures": 0,
            "category_thresholds": {"memory": 1.0},
        },
    )

    assert response.status_code == 200
    assert response.json()["passed"] is True
    assert response.json()["reasons"] == []
