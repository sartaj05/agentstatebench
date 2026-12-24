# Architecture

AgentStateBench separates benchmark orchestration from agent-specific integrations.

## System diagram

```mermaid
flowchart LR
    Config["JSON config"] --> CLI["CLI"]
    CLI --> Factory["Adapter factory"]
    Factory --> Source["Source adapter"]
    Factory --> Target["Target adapter"]
    Source --> Runner["BenchmarkRunner"]
    Target --> Runner
    Runner --> Compare["Comparison rules"]
    Compare --> Report["Report model"]
    Report --> Renderers["JSON / HTML / Markdown / JUnit"]
    Report --> History["History and baselines"]
    Renderers --> API["FastAPI execution API"]
    API --> Frontend["React frontend"]
```

The runner owns lifecycle and state migration. Adapters own provider behavior. Comparison
rules produce structured evidence, while renderers consume the report model and should
not call adapters or mutate benchmark state.

## Scenario execution sequence

```mermaid
sequenceDiagram
    participant C as CLI
    participant R as Runner
    participant S as Source adapter
    participant T as Target adapter
    participant X as Comparison
    participant O as Report
    C->>R: load config and scenarios
    R->>S: export_state()
    R->>T: import_state(selected components)
    loop each scenario and repeat
        R->>S: run(scenario)
        R->>T: run(scenario)
        R->>X: compare observations
        X-->>R: comparison and issues
    end
    R->>O: aggregate metrics and summaries
    O-->>C: render or save report
```

## Runtime flow

1. `config.py` validates a JSON benchmark definition.
2. `adapters.factory` builds the configured source and target adapters from its registry.
3. `BenchmarkRunner` exports source state and imports only configured components into the target.
4. Every scenario runs against both adapters.
5. `comparison.py` applies the rule for that scenario category.
6. Reporting modules serialize the complete result.

Reports include `schema_version` and the logical source/target adapter names so consumers can validate and route results without inspecting configuration files.

The FastAPI service exposes typed endpoints for configuration, scenarios, projects,
profiles, suites, schedules, benchmark jobs, history, quality gates, adapter health, and
report validation. The React dashboard uses those endpoints for live execution and falls
back to local report loading when an API is not available.

Every report also includes aggregated latency, token, scenario-count, and adapter-error metrics for quick trend analysis.

The `issues` summary counts structured comparison issues by severity for automation and dashboard consumers.

Scenarios may include a `tags` array. The CLI `--tag` filter requires every requested tag to be present, while preserving the order from the configuration file.

Configuration loading expands `${VARIABLE}` and `${VARIABLE:-fallback}` placeholders recursively in objects and arrays before validation.

Benchmark configurations use schema version `1.0` today. The field is optional for backwards compatibility, but an explicitly unsupported version is rejected.

Each failed comparison also exposes structured issues with a stable code, message, and severity. Approximate behavior matchers use warning severity; strict state and access-control differences remain errors.

Adapter exceptions are captured as failed observations. The runner continues with later scenarios and stores the exception type and message in the report.

Run `agentstatebench doctor [config]` to validate both configured adapters and inspect their initial state counts before executing scenarios.

Use `agentstatebench doctor --format json` for machine-readable adapter diagnostics.

Use `agentstatebench config --format json` to inspect validated configuration metadata without exposing configured memory values.

Saved reports support the same `--category`, repeated `--scenario`, and repeated `--tag` filters as benchmark runs; filtered summaries and metrics are recalculated locally.

Use `agentstatebench report current.json --baseline previous.json --fail-on-regression` to compare a run with a baseline and fail CI when pass rate, failure counts, or category failures regress.

`agentstatebench init` never overwrites an existing file unless `--force` is supplied explicitly.

The runner closes adapters by default after a run. Pass `close_adapters=False` to `BenchmarkRunner` when an integration intentionally reuses an adapter instance across runs.

Use `agentstatebench test --isolate-scenarios` to restore source and target state to their post-migration baselines before each scenario, preventing stateful scenarios from leaking mutations into later checks.

State-import exceptions are captured as `migration_error`; the run still emits scenario diagnostics, but the overall report status is failed.

Transient scenario failures can set `metadata.retries` to a non-negative integer. The observation records how many attempts were used before success or final failure.

Performance scenarios support `metadata.max_latency_ms` and `metadata.max_token_count` budgets for target-agent limits, alongside `metadata.max_slowdown_ratio`.

Available report renderers are terminal text, JSON, JSON Lines, CSV, HTML, Markdown, and JUnit XML. Markdown is useful for pull-request summaries; JSON Lines and JUnit XML are intended for streaming and CI test-result ingestion, while CSV is convenient for spreadsheet analysis.

The optional history writer stores each JSON report as an immutable timestamped file. `agentstatebench history` lists those files for lightweight local trend inspection.

Use `agentstatebench history --format json` for machine-readable archived-run summaries.

CI can use `--min-pass-rate` and `--max-failures` as quality gates. The JSON report is written before the CLI returns a failing exit code, so failed runs remain inspectable.

Use `--fail-on-warning` when warning-level approximate behavior issues should fail the quality gate too.

Migration summaries list changed state components and whether migration was applied. Use `agentstatebench test --dry-run-migration` to inspect the planned migration without mutating the target adapter.

Migration summaries include source and target-before/after state fingerprints for audit-friendly integrity checks.

Use repeated `--redact-memory key` options to replace selected memory values with `[REDACTED]` in persisted reports and history. Redaction is applied at serialization time, leaving adapter state untouched.

Sensitive-looking memory keys are redacted by default during serialization. The redaction
layer also scrubs matching values from observation output and issue messages, while the
adapter retains its original in-memory state during execution.

Every serialized state snapshot includes a deterministic SHA-256 fingerprint. When memory redaction is enabled, the fingerprint is calculated from the redacted representation.

Memory stores support `get`, `set`, `delete`, `clear`, `snapshot`, and `replace`, allowing benchmarks to verify both preservation and intentional removal behavior.

## Adapter contract

An adapter implements four operations:

- `name`: identify the connected agent.
- `run(scenario)`: execute a scenario and return an `AgentObservation`.
- `export_state()`: expose portable state as a `StateSnapshot`.
- `import_state(state, components)`: import only the requested components.

This keeps provider details out of the benchmark engine. Memory-specific persistence follows the same pattern through the `MemoryStore` contract; the included `InMemoryMemoryStore` and `SqliteMemoryStore` cover ephemeral and local persistent development. The built-in OpenAI-compatible adapter demonstrates a standard-library HTTP integration, while future LangGraph or hosted-model adapters can reuse the runner, comparison rules, CLI, and report formats.

Integrations can call `register_adapter("name", builder)` during application setup. A builder receives the adapter configuration and logical name, and returns an object implementing `AgentAdapter`.

## Comparison rules

The initial rules are intentionally explicit:

- `memory`: state dictionaries must match; an `expected` output and `metadata.expected_memories` state assertions are checked when supplied.
- `behavior`: exact, `contains`, `regex`, or semantic `json` matching can validate an `expected` output; without an expected value, normalized source and target outputs must match.
- `permissions`: permission sets must match exactly and can declare `required_permissions`, `forbidden_permissions`, or `expected_permissions` policy fields.
- `tools`: available tools and tool calls must match exactly and can declare required, forbidden, or expected tool policies, including ordered `expected_tool_calls`.
- `performance`: target latency must remain below the configured slowdown ratio.

Approximate language evaluation can be added later as a separate evaluator so strict invariants remain strict.

