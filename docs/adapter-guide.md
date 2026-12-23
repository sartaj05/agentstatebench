# Adapter implementation guide

AgentStateBench keeps provider-specific code behind the `AgentAdapter` protocol. An
adapter represents one source or target agent and exposes the same lifecycle to the
runner, regardless of whether the underlying agent uses a model API, a framework, or a
local memory store.

## Contract

An adapter implements these members:

| Member | Responsibility |
| --- | --- |
| `name` | Return a stable, human-readable adapter name for reports. |
| `run(scenario)` | Execute one `Scenario` and return an `AgentObservation`. |
| `export_state()` | Return portable memories, permissions, and tools as a `StateSnapshot`. |
| `import_state(state, components)` | Import only the requested state components. |
| `close()` | Release database connections, clients, files, and other resources. |

The protocol is defined in `backend/src/agentstatebench/adapters/base.py`. The shared models are
in `backend/src/agentstatebench/models.py`.

## Implementation rules

1. Keep provider-specific behavior inside the adapter. The runner should not need to
   know how an agent calls a model or stores memory.
2. Return the state observed after the scenario in `AgentObservation.state` so the
   comparison engine can detect drift.
3. Return tool names in `AgentObservation.tool_calls` in execution order.
4. Treat `permissions` and `tools` as capabilities to compare carefully. Do not copy
   them unless the benchmark explicitly requests those components.
5. Make `import_state` component-aware. Unknown components should fail clearly rather
   than being silently ignored.
6. Capture or raise provider failures consistently. The runner records adapter
   exceptions as failed observations with the exception type and message.
7. Make `close()` safe to call after success or failure.

## Working example

[`examples/custom_adapter.py`](../backend/examples/custom_adapter.py) is a complete in-process
adapter. It implements the contract, migrates memory, returns observations, and runs a
one-scenario benchmark through `BenchmarkRunner`.

Run it from an installed checkout:

```bash
cd backend
python -m pip install -e .
python examples/custom_adapter.py
```

The example prints a JSON report with a passed `adapter-recall` comparison. It uses no
credentials and no network calls, so it is suitable for local development and CI.

## Registering an adapter

For an in-process integration, register a builder before calling `build_adapter`:

```python
from agentstatebench.adapters.factory import register_adapter
from examples.custom_adapter import build_example_adapter

register_adapter("example", build_example_adapter)
```

The registration is process-local. A future plugin-entry-point workflow can make
third-party adapters discoverable without changing the runner or report formats.

## OpenAI-compatible adapter

The built-in `openai` adapter uses the standard library to call a compatible
`/chat/completions` endpoint. It supports API-key and local endpoints, portable memory,
permissions, tools, optional tool schemas, response tool-call observation, and token
usage reporting. It does not execute tools; tool execution remains the responsibility
of the integration that owns those tools.

Example configuration:

```json
{
  "type": "openai",
  "base_url": "${OPENAI_BASE_URL:-https://api.openai.com/v1}",
  "api_key": "${OPENAI_API_KEY}",
  "model": "your-model-name",
  "timeout_seconds": 30
}
```

For a local compatible server, omit `api_key` and set `base_url` to the local endpoint.
The tests inject a fake transport, so CI never calls a real model provider.

## SQLite-backed agent example

[`examples/sqlite_agent.py`](../backend/examples/sqlite_agent.py) is a deterministic adapter that
uses the built-in `SqliteMemoryStore` for persistent memory. It demonstrates that the
same adapter contract can sit on top of a local database, and that memory can survive a
close-and-reopen cycle.

Run it with:

```bash
cd backend
python examples/sqlite_agent.py
```

The example uses temporary database files, migrates memory from a source adapter to a
target adapter, and prints a passed `sqlite-memory-recall` report. In an application,
provide a stable `memory_path` and `memory_namespace` to persist the agent's memory.

## Reusable contract test

The package exposes `assert_adapter_contract` for integration projects that want to run
the same lifecycle checks against their adapter:

```python
from agentstatebench.testing import assert_adapter_contract


def test_my_adapter_contract():
    assert_adapter_contract(lambda config, name: MyAdapter(config, name=name))
```

The helper checks names, observations, state snapshots, per-component state import, and
rejection of unsupported components. Keep provider-specific behavior tests alongside it.

## Adapter checklist

Before calling an adapter production-ready, add tests for:

- State export and import for every supported component.
- Missing memories and unknown tools.
- Permission and tool-call invariants.
- Provider exceptions and timeout behavior.
- Resource cleanup in `close()`.
- Credential handling and redaction of sensitive state.
