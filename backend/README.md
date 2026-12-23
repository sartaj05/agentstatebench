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
- `GET /api/scenarios` - configured scenarios
- `POST /api/runs` - run a benchmark and return its JSON report
- `GET /api/runs` - list reports from the current API process
- `GET /api/runs/{run_id}` - retrieve one report

Use `--config path/to/benchmark.json` or `AGENTSTATEBENCH_CONFIG` to select a default
configuration. CORS allows the local Vite frontend ports by default; override them with
`AGENTSTATEBENCH_CORS_ORIGINS` when needed.
