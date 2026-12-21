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

## 0.1.0

- Initial local benchmark runner with mock and SQLite-backed memory adapters.
- Added JSON, JSONL, CSV, HTML, Markdown, JUnit, terminal, and history reporting.
- Added migration controls, retries, quality gates, redaction, and GitHub Actions CI.
