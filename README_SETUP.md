# AgentStateBench setup guide

This guide explains how to clone AgentStateBench from GitHub, install the backend and frontend, run a benchmark, start the dashboard, run tests, and use Docker Compose.

## Requirements

Install these tools before starting:

- Git
- Python 3.11 or newer
- Node.js 20 or newer with npm
- Docker Desktop only if you want to use Docker Compose

The default benchmark uses the local MockAgent. No OpenAI key, cloud account, or paid service is required for the demo.

## Clone from GitHub

Replace the URL with the repository URL shown on GitHub.

    git clone https://github.com/YOUR-ACCOUNT/YOUR-REPOSITORY.git
    cd YOUR-REPOSITORY

The project root contains backend, frontend, docs, config, and docker-compose.yml.

## Backend setup

### Windows PowerShell

    cd backend
    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    python -m pip install -e ".[dev]"
    python -m pip install -e ".[api]"

If PowerShell blocks virtual environment activation:

    Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
    .\.venv\Scripts\Activate.ps1

### Linux or macOS

    cd backend
    python3.11 -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -e ".[dev]"
    python -m pip install -e ".[api]"

Keep the virtual environment active whenever you run backend commands.

## Run the first demo

From the backend directory:

    python -m agentstatebench --version
    python -m agentstatebench demo

The demo creates:

- backend/reports/demo.json
- backend/reports/demo.html

Open demo.html in a browser for a standalone report.

You can also use the installed command:

    agentstatebench demo

If that command is not found, use python -m agentstatebench demo and confirm that backend/.venv is active.

## Run a benchmark from the CLI

Run the default local configuration:

    python -m agentstatebench test

Create a starter configuration:

    python -m agentstatebench init

Validate a configuration:

    python -m agentstatebench config examples/local-benchmark.json

Write a JSON report:

    python -m agentstatebench test examples/local-benchmark.json --output reports/benchmark.json

Render reports:

    python -m agentstatebench report reports/benchmark.json --format html --output reports/benchmark.html
    python -m agentstatebench report reports/benchmark.json --format markdown --output reports/benchmark.md
    python -m agentstatebench report reports/benchmark.json --format csv --output reports/benchmark.csv
    python -m agentstatebench report reports/benchmark.json --format junit --output reports/benchmark.xml

Validate a report and run a quality gate:

    python -m agentstatebench validate-report reports/benchmark.json --strict
    python -m agentstatebench quality reports/benchmark.json --min-pass-rate 1 --max-failures 0

Run the security benchmark:

    python -m agentstatebench test examples/security-benchmark.json --output reports/security.json

See all CLI commands:

    python -m agentstatebench --help

## Start the API backend

Open a second terminal, then activate the backend environment.

Windows:

    cd backend
    .\.venv\Scripts\Activate.ps1
    agentstatebench-api --host 127.0.0.1 --port 8000

Linux or macOS:

    cd backend
    source .venv/bin/activate
    agentstatebench-api --host 127.0.0.1 --port 8000

Useful URLs:

- API health: http://127.0.0.1:8000/api/health
- API documentation: http://127.0.0.1:8000/docs
- OpenAPI schema: http://127.0.0.1:8000/openapi.json

To use another configuration:

    agentstatebench-api --config examples/security-benchmark.json --host 127.0.0.1 --port 8000

## Start the React dashboard

Keep the API running and open a third terminal from the repository root.

    cd frontend
    npm ci
    npm run dev

Open http://localhost:5173.

The Vite server proxies /api requests to the local API. The Run benchmark button starts a real benchmark job and shows progress in the dashboard.

For offline report review:

1. Run the demo from backend.
2. Open the dashboard.
3. Select Load report JSON.
4. Choose backend/reports/demo.json.

## Environment variables

Templates are available in backend/.env.example and frontend/.env.example. They are examples only; do not commit real secrets.

Backend variables:

    AGENTSTATEBENCH_CONFIG=examples/local-benchmark.json
    AGENTSTATEBENCH_HISTORY_DIR=reports/history
    AGENTSTATEBENCH_SETTINGS_PATH=reports/workspace-settings.json
    AGENTSTATEBENCH_CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
    AGENTSTATEBENCH_API_KEY=YOUR_LOCAL_API_KEY
    AGENTSTATEBENCH_JOB_DB=reports/agentstatebench-jobs.sqlite3
    AGENTSTATEBENCH_REPORT_DB=reports/agentstatebench-reports.sqlite3

PowerShell example:

    $env:AGENTSTATEBENCH_API_KEY = "change-this-local-secret"

Linux or macOS example:

    export AGENTSTATEBENCH_API_KEY="change-this-local-secret"

If API-key authentication is enabled, set the same value in the frontend:

    VITE_API_BASE_URL=http://127.0.0.1:8000
    VITE_API_KEY=YOUR_LOCAL_API_KEY

Vite variables beginning with VITE_ are included in the browser bundle. Never put production secrets in frontend source code.

## Docker Compose

From the repository root:

    docker compose up --build

Open:

- Dashboard: http://localhost:3000
- API documentation: http://localhost:8000/docs

Stop the services:

    docker compose down

Compose stores reports, job databases, history, and workspace settings in the named agentstatebench-data volume. To delete that local volume too:

    docker compose down -v

The -v command deletes persisted Compose data. Use it only when you intentionally want a clean reset.

## Tests and verification

Backend tests:

    cd backend
    .\.venv\Scripts\Activate.ps1
    python -m pytest -m "not integration"

Backend linting:

    ruff check .

Windows verification:

    .\scripts\verify.ps1

Windows verification without the demo:

    .\scripts\verify.ps1 -SkipDemo

Linux or macOS verification:

    ./scripts/verify.sh

Build the Python package:

    python -m build --sdist --wheel

Frontend tests and build:

    cd frontend
    npm ci
    npm test
    npm run build

## Pull updates later

From an existing clone:

    git status
    git pull

If backend dependency files changed:

    cd backend
    .\.venv\Scripts\Activate.ps1
    python -m pip install -e ".[dev]"
    python -m pip install -e ".[api]"

If frontend dependency files changed:

    cd frontend
    npm ci

After pulling, run the relevant tests:

    cd backend
    python -m pytest -m "not integration"
    ruff check .

    cd ..\frontend
    npm test
    npm run build

Do not commit API keys, .env.local files, database files, or private benchmark reports.

## Common problems

### Python is not found

Install Python 3.11 or newer and confirm it is on PATH:

    py -3.11 --version

### Backend command is not found

Activate backend/.venv and use:

    python -m agentstatebench demo

### Dashboard shows API offline

Start agentstatebench-api on port 8000. If you use another port, set VITE_API_BASE_URL to that API origin and restart Vite.

### A port is already in use

Stop the process using port 5173, 8000, or 3000, or select another API port and update VITE_API_BASE_URL.

### Docker fails

Start Docker Desktop and confirm:

    docker compose version

## More documentation

- Architecture: docs/architecture.md
- Testing: docs/testing.md
- Adapter guide: docs/adapter-guide.md
- Contribution guide: CONTRIBUTING.md
- Security policy: SECURITY.md
- Backend notes: backend/README.md
- Frontend notes: frontend/README.md

