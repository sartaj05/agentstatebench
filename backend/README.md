# AgentStateBench backend

This directory contains the Python benchmark engine, CLI, adapters, examples, schemas,
tests, and verification scripts. The repository-level project overview is available in
the parent [README](../README.md).

Install and run from this directory:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m agentstatebench demo
```

## FastAPI backend

Install the API dependencies and start the local service:

```powershell
python -m pip install -e ".[api]"
agentstatebench-api
```

The service listens on `http://127.0.0.1:8000` by default. Useful endpoints:

- `GET /api/health` - service and version status
- `GET /api/config` - active benchmark configuration summary
- `GET /api/adapters/health` - validate source and target adapter health
- `GET/PUT /api/scenario-config` - inspect or edit scenario descriptions and tags
- `GET/PUT /api/workspace` - read or update the local workspace label
- `GET /api/scenarios` - configured scenarios
- `POST /api/runs` - run a benchmark and return its JSON report
- `POST /api/runs/jobs` - start a background benchmark job
- `GET /api/runs/jobs/{job_id}` - poll job progress and retrieve its report
- `POST /api/runs/jobs/{job_id}/cancel` - cancel a queued or running job
- `GET /api/runs/jobs` - list recent benchmark jobs
- `GET /api/runs` - list reports from the current API process
- `GET /api/history` - return run history with pass-rate and latency trends
- `POST /api/quality-gate` - evaluate editable quality thresholds for a report
- `GET /api/runs/{run_id}` - retrieve one report
- `GET /api/runs/{run_id}/export?format=csv` - download a report as CSV
- `POST /api/reports/validate` - validate a loaded report against the report schema

Use `--config path/to/benchmark.json` or `AGENTSTATEBENCH_CONFIG` to select a default
configuration. CORS allows the local Vite frontend ports by default; override them with
`AGENTSTATEBENCH_CORS_ORIGINS` when needed.

Set `AGENTSTATEBENCH_HISTORY_DIR=reports/history` to archive API reports as JSON and
reload them after the API restarts.

Set `AGENTSTATEBENCH_SETTINGS_PATH=reports/workspace-settings.json` to persist the
workspace label and scenario editor settings across API restarts.
