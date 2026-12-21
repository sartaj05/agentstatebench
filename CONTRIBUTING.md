# Contributing to AgentStateBench

Thanks for helping make stateful-agent migrations safer.

## Development setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

Before opening a pull request, run:

```powershell
python -m pytest
ruff check .
```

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

