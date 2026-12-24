# Changelog

All notable changes to AgentStateBench are documented here.

## Unreleased

- Added expected memory, permission, tool, and ordered tool-call assertions.
- Added semantic JSON behavior matching and scenario repetition.
- Added scenario listing, report validation, baseline comparison, latest-history baselines,
  and report stdout streaming.
- Added benchmark run IDs, adapter state export, namespaced memory stores, and memory JSON
  import/export helpers.
- Added advanced benchmark examples, category summaries, and stdin configuration support.
- Added quiet, JSON/JSONL, CSV, fail-fast, baseline-aware, and quality-gate CLI workflows.
- Added scenario isolation, iteration numbers, retry backoff, attempt metrics, detailed state
  diffs, stable issue codes, and stronger report validation.
- Added adapter fingerprints, state import/export redaction, namespace-aware mock memory, and
  CSV diagnostics for config, listing, doctor, history, compare, and quality commands.
- Added stdout report streaming, duration and pass-rate fields, performance summaries, and
  pass-rate history columns.

## 0.1.2 - 2026-12-24

### Added

- Added API health details, cancellable background jobs, job retention, scenario enable/disable
  controls, tag management, pagination, and report archive management.
- Added JSON, CSV, HTML, Markdown, and comparison exports with stable filenames.
- Added dashboard error recovery, loading feedback, toast notifications, keyboard shortcuts, and
  active hash navigation.
- Added API integration, frontend validation, and dependency-audit workflows.

## 0.1.1 - 2026-12-23

### Added

- Synchronized project status documentation and added the one-command `agentstatebench demo`
  workflow.
- Added PowerShell/Linux verification helpers, package build validation, and a GitHub Release
  workflow for PyPI trusted publishing.
- Added the adapter implementation guide, reusable adapter contract tests, an OpenAI-compatible
  adapter, and a SQLite-backed agent example.
- Added formal scenario/report schemas, improved HTML reports, history trends, and category
  quality gates.
- Added permission-escalation and forbidden-tool security scenarios plus a repeatable performance
  workload fixture.
- Separated offline tests from optional integration tests and improved contributor onboarding
  with architecture diagrams.

### Security and compatibility

- Added safe default redaction for sensitive-looking memory keys and matching values in report
  output and issue messages.
- Added report validation against the packaged report schema and documented the adapter contract.

## 0.1.0

- Initial local benchmark runner with mock and SQLite-backed memory adapters.
- Added JSON, JSONL, CSV, HTML, Markdown, JUnit, terminal, and history reporting.
- Added migration controls, retries, quality gates, redaction, and GitHub Actions CI.
