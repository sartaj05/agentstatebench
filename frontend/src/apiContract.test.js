import { describe, expect, it, vi } from "vitest";

import { apiFetch, buildRunRequest } from "./App";

describe("frontend API contract", () => {
  it("builds a backend-compatible run request", () => {
    expect(buildRunRequest({
      suiteId: "suite-smoke",
      preset: "memory",
      repeat: "3",
      dryRunMigration: true,
      failFast: true,
    })).toEqual({
      suite_id: "suite-smoke",
      category: "memory",
      repeat: 3,
      dry_run_migration: true,
      fail_fast: true,
    });
  });

  it("preserves request headers through the API wrapper", async () => {
    globalThis.fetch = vi.fn(() => Promise.resolve({ ok: true, status: 200 }));

    await apiFetch("/api/health", {
      headers: { "Content-Type": "application/json" },
    });

    const [, options] = globalThis.fetch.mock.calls[0];
    expect(options.headers.get("Content-Type")).toBe("application/json");
  });
});
