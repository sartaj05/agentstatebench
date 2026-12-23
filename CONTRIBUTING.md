# Contributing to AgentStateBench

Thanks for helping make stateful-agent migrations safer.

## Development setup

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

Before opening a pull request, run:

```powershell
cd backend
python -m pytest -m "not integration"
ruff check .
```

From the repository root, run `backend/scripts/verify.ps1` on Windows or
`backend/scripts/verify.sh` on Linux/macOS. Optional live adapter tests are marked
`integration`; see [`docs/testing.md`](docs/testing.md) for the environment variables
and explicit command.

## Repository map

- `backend/src/agentstatebench/`: package code, CLI, runner, comparison rules, and adapters.
- `backend/examples/`: runnable local configurations and adapter examples.
- `backend/tests/`: offline unit/contract tests; `backend/tests/integration/` contains optional live tests.
- `docs/`: architecture, adapter, testing, and workload guides.
- `backend/schemas/`: public scenario and report JSON Schemas.
- `backend/scripts/`: repeatable verification helpers used before review.
- `frontend/`: React/Vite dashboard for generated JSON reports.

## Making a feature change

1. Start with a focused test or fixture that describes the behavior.
2. Keep provider-specific code in an adapter; keep orchestration provider-neutral.
3. Update the relevant guide, schema, or example when a public behavior changes.
4. Run the offline suite and Ruff, then inspect `git diff --check`.
5. Use one focused commit with a conventional message such as `feat: add ...` or
   `test: add ...`.

The runtime flow and ownership boundaries are documented in
[`docs/architecture.md`](docs/architecture.md). If a change crosses a boundary shown
in the diagrams, update the diagram and its test in the same commit.

## Contribution guidelines

- Keep the core runner independent of external providers.
- Add or update tests with behavior changes.
- Keep report fields JSON-serializable and backwards-compatible where practical.
- Use adapters for integrations rather than putting provider-specific logic in the runner.
- Document new configuration fields and failure modes.

## Commit and pull-request flow

Use one focused commit per feature or fix. A useful sequence is:

```text
chore: initialize project metadata
feat: add benchmark configuration and mock adapter
feat: add source-target runner and comparison rules
feat: add CLI and report renderers
docs: add architecture and contributor guidance
```

Keep commits small enough to review and make each commit pass the tests when possible.

