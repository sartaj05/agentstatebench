# Repeatable performance workload

`backend/examples/performance-benchmark.json` is a credential-free workload fixture for
comparing repeatable local operations. It covers memory reads and writes, text
behavior, permission snapshots, an allowed tool call, and a denied tool request.

Run it once or repeat every scenario to make latency distributions more useful:

```powershell
cd backend
agentstatebench test examples/performance-benchmark.json `
  --repeat 5 --output reports/performance.json --format json
```

The report contains p50, p95, and p99 latency for both adapters. Each fixture scenario
has a generous local latency budget so the workload checks measurement and reporting
without depending on a particular machine speed. For CI, compare the saved report with
a baseline or use the category quality gate on a separate performance category.
