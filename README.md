# AgentStateBench

For a fresh GitHub clone, use the complete [README setup guide](README_SETUP.md).

Open-source reliability and portability testing for stateful AI agents.

AgentStateBench runs the same scenarios against a source agent and a target agent, optionally migrates selected state, and reports differences in memory, behavior, permissions, tools, and performance. The first release is deliberately local and deterministic so the benchmark flow can be developed without credentials or paid services.

## Current status

The foundation release is an Alpha-quality local benchmark runner. It includes:

- A Python 3.11+ package with a stable adapter contract.
- JSON configuration with validation and a starter config generator.
- A deterministic local `MockAgent` for development and CI.
- Selective state migration for memories, permissions, and tools.
- Category-aware comparison rules.
- JSON, terminal, and self-contained HTML reports.
- CLI smoke tests and GitHub Actions CI.

The current implementation also includes Markdown, CSV, JSON Lines, JUnit, baseline,
history, quality-gate, state export/import, redaction, retry, scenario isolation, and
report-validation workflows.

The current release preparation target is `0.1.2`; see
[`docs/release-0.1.2.md`](docs/release-0.1.2.md) for the publication checklist.

The built-in OpenAI-compatible adapter and a SQLite-backed agent example are available.
The shipped `backend/examples/security-benchmark.json` adds permission-escalation and forbidden-tool
scenarios that run against the credential-free MockAgent.
Other provider and framework integrations are not implemented yet; they should be added
as adapters without changing the runner or report formats.
The React dashboard lives in `frontend/` and connects to the FastAPI service for live
benchmark jobs, progress streaming, history, project/workspace management, profiles,
scenario suites, schedules, configuration validation, and report exports. It can also
load a generated JSON report for offline review.

## Flow

```text
JSON config
    |
    v
Build source + target adapters
    |
    v
Migrate selected state components
    |
    v
Run identical scenarios on both agents
    |
    v
Compare category-specific observations
    |
    v
Write JSON / terminal / HTML report
```

Memory is migrated by default. Permissions and tools are intentionally compared without being copied, which makes accidental access changes visible.

## Repository structure

```text
backend/src/agentstatebench/
├── adapters/       Adapter contract, factory, and local mock agent
├── reporting/      JSON, terminal, and HTML renderers
├── cli.py          init, config, test, and report commands
├── comparison.py   Category-aware comparison rules
├── config.py       JSON config loading and validation
├── models.py       Serializable domain models
└── runner.py       Source-versus-target orchestration

backend/examples/   Example benchmark configuration
backend/tests/      Unit and CLI smoke tests
docs/               Architecture and extension notes
frontend/           React/Vite dashboard
```

## Installation

Requirements: Python 3.11+ and Git.

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

## Quick start

Run the backend commands below from the `backend/` directory.

Create and validate a starter config:

```powershell
agentstatebench init
agentstatebench config
agentstatebench --version
```

Run the credential-free local demo in one command:

```powershell
agentstatebench demo
```

The demo runs the local example, applies a strict quality gate, validates the saved
report, and writes an HTML report to `reports/demo.html`.

Run the security benchmark example:

```powershell
agentstatebench test examples/security-benchmark.json --output reports/security.json
```

It checks that a target keeps only approved permissions and tools and does not invoke
the forbidden shell tool.

Run the benchmark and write a JSON report:

```powershell
agentstatebench test
agentstatebench test --output -
```

Render the saved report:

```powershell
agentstatebench report
agentstatebench report --format html --output reports/benchmark.html
agentstatebench report --format markdown --output reports/benchmark.md
agentstatebench report --format junit --output reports/benchmark.xml
agentstatebench report --format jsonl --output reports/benchmark.jsonl
agentstatebench report --format csv --output reports/benchmark.csv
agentstatebench list --format csv
agentstatebench validate-report reports/benchmark.json --strict
agentstatebench quality reports/benchmark.json --min-pass-rate 1 --max-failures 0
agentstatebench quality reports/benchmark.json --category-threshold memory=1.0 --category-threshold behavior=0.95
agentstatebench quality reports/benchmark.json --format csv
agentstatebench compare reports/benchmark.json reports/previous.json --fail-on-regression
agentstatebench export-state agentstatebench.json --output reports/source-state.json
agentstatebench import-state agentstatebench.json reports/source-state.json --adapter target
```

For automation, `agentstatebench test` also supports `--quiet`, `--format json` or
`--format jsonl`, `--fail-fast`, `--isolate-scenarios`, `--repeat`, and direct baseline
comparison with `--baseline latest --baseline-history reports/history`.

Saved reports include a unique run ID, pass rate, elapsed duration, latency percentiles,
retry metrics, and structured issue codes. Memory keys resembling passwords, tokens,
API keys, credentials, or payment data are redacted automatically; add `--redact-memory
KEY` for additional keys. Use `--output -` to stream a JSON report to stdout.

Use repeated `--category-threshold CATEGORY=RATE` options to require a minimum pass rate
for individual categories. The same thresholds work with `test`, `quality`, and
`compare`; a failed category gate is included in the regression reasons and can fail CI
with `--fail-on-regression`.

The same commands work without installing the console script:

```powershell
python -m agentstatebench test
```

Review archived runs and their movement over time:

```powershell
agentstatebench history reports/history --trends
agentstatebench history reports/history --trends --format json
```

Trend output summarizes the oldest-to-newest pass-rate change and source/target p95
latency change across the selected history entries.

## Configuration

The starter configuration is written to `agentstatebench.json`. A minimal source/target setup looks like this:

```json
{
  "schema_version": "1.0",
  "project": "Local migration check",
  "migration": { "components": ["memories"] },
  "source": {
    "type": "mock",
    "memories": { "favorite_color": "blue" },
    "permissions": ["memory.read"],
    "tools": ["calculator"]
  },
  "target": {
    "type": "mock",
    "memories": {},
    "permissions": ["memory.read"],
    "tools": ["calculator"]
  },
  "scenarios": [
    {
      "id": "memory-recall",
      "category": "memory",
      "prompt": "recall favorite_color",
      "expected": "blue"
    }
  ]
}
```

Supported categories are `memory`, `behavior`, `permissions`, `tools`, and `performance`. The `MockAgent` understands `remember key=value`, `recall key`, `forget key`, `clear memory`, `describe permissions`, `use tool name`, and ordinary echo prompts.

String values may reference environment variables using `${VARIABLE}` or provide a default using `${VARIABLE:-fallback}`. Missing variables without defaults fail configuration validation instead of silently producing an incomplete run.

The formal schema for individual scenarios is available at
[`backend/schemas/scenario.schema.json`](backend/schemas/scenario.schema.json). The shipped benchmark
examples are validated against it in CI.

For a repeatable local workload, run
[`backend/examples/performance-benchmark.json`](backend/examples/performance-benchmark.json) with
`--repeat 5`. The fixture covers memory, behavior, permission, tool, and denied-tool
operations and produces p50/p95/p99 latency metrics; see
[`docs/performance-benchmark.md`](docs/performance-benchmark.md).

Saved benchmark reports are validated against the formal
[`backend/schemas/report.schema.json`](backend/schemas/report.schema.json) schema before semantic
strictness checks run.

## Development

Run tests and linting:

```powershell
cd backend
python -m pytest -m "not integration"
ruff check .
```

The default test suite is fully offline. Optional live adapter checks are marked
`integration`; see [`docs/testing.md`](docs/testing.md) for the required environment
variables and explicit command.

Run the complete local verification workflow, including the isolated demo:

```powershell
cd backend
./scripts/verify.ps1
```

On Linux or macOS:

```bash
cd backend
./scripts/verify.sh
```

Pass `-Coverage` to the PowerShell script or `--coverage` to the shell script to include
the coverage report. Use `-SkipDemo` or `--skip-demo` when only linting and tests are needed.

Validate the source distribution and wheel locally:

```powershell
cd backend
python -m build --sdist --wheel
```

To integrate a real agent, implement the `AgentAdapter` protocol in `backend/src/agentstatebench/adapters/` and extend the adapter factory. See [docs/architecture.md](docs/architecture.md) and the [adapter implementation guide](docs/adapter-guide.md).

## React frontend

Start the API from one terminal:

```powershell
cd backend
pip install -e ".[api]"
agentstatebench-api --host 127.0.0.1 --port 8000
```

Start the dashboard in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The dashboard uses the Vite `/api` proxy to reach the
backend, so **Run benchmark** executes a real API job and displays live progress. For
offline review, run `agentstatebench demo` from `backend/`, then use **Load report JSON**
to select `backend/reports/demo.json`.

### Optional API-key authentication

Set the same secret in both environments when the API should require authentication:

```powershell
$env:AGENTSTATEBENCH_API_KEY = "YOUR_LOCAL_API_KEY"
$env:VITE_API_KEY = "YOUR_LOCAL_API_KEY"
```

The frontend sends `X-API-Key` on API requests and uses polling instead of native
`EventSource` when authentication is enabled, because native `EventSource` cannot attach
custom headers.

CI runs the local example benchmark and uploads JSON, JUnit, and history reports as build artifacts.
Publishing a GitHub Release starts `.github/workflows/release.yml`, which reruns lint and
tests, builds the source distribution and wheel, checks the package metadata, and publishes
the artifacts through PyPI trusted publishing.

## Run with Docker Compose

Build and start the API plus React dashboard together:

```powershell
docker compose up --build
```

Open `http://localhost:3000` for the dashboard and `http://localhost:8000/docs` for the API.

Docker Compose stores job databases, reports, history, and workspace settings in the
named `agentstatebench-data` volume so they survive container recreation. Remove that
volume explicitly when a clean data reset is intended.

The production workflow builds both deployable artifacts on `v*` tags or manual dispatch.
It publishes the backend distribution and frontend bundle as GitHub Actions artifacts.
See [the 0.1.2 release checklist](docs/release-0.1.2.md) for local and deployment verification.

## Roadmap

### Completed foundation

- [x] Python package, configuration validation, CLI, local MockAgent, runner, and reports.
- [x] Selective memory migration and permission/tool comparison policies.
- [x] Exact, contains, regex, semantic JSON, retry, isolation, and performance checks.
- [x] Baselines, history, quality gates, state fingerprints, safe default redaction, and report validation.
- [x] JSON, JSONL, CSV, HTML, Markdown, JUnit, and terminal reporting.
- [x] FastAPI execution API with typed responses, standard errors, job persistence, live progress, and API-key support.
- [x] React dashboard integration for runs, history, projects, profiles, suites, schedules, configuration, and diagnostics.

### Next implementation milestones

- [ ] Public adapter examples and reusable adapter contract tests.
- [ ] Real provider and framework adapters, beginning with one optional integration.
- [x] Package build validation in development dependencies and CI.
- [x] GitHub Release workflow with PyPI trusted publishing.
- [ ] First public package publication and repository trusted-publisher configuration.
- [x] Scenario and report schemas for external tooling.
- [ ] Larger integration-scale performance and security benchmarks.

## License

AgentStateBench is released under the [MIT License](LICENSE).

