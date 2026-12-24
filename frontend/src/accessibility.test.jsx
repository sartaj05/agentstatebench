import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import axe from "axe-core";

import App from "./App";

const scenario = {
  id: "memory-recall",
  category: "memory",
  description: "Recall migrated memory",
  tags: ["memory"],
  enabled: true,
};

function mockResponse(payload) {
  return Promise.resolve({ ok: true, status: 200, json: async () => payload });
}

function installApiMock() {
  globalThis.fetch = vi.fn((input) => {
    const path = String(input);
    if (path.includes("/api/health")) return mockResponse({ status: "ok", report_count: 0, active_jobs: 0, job_count: 0, job_retention: 100 });
    if (path.includes("/api/history")) return mockResponse({ entries: [], trends: { runs: 0 } });
    if (path.includes("/api/adapters/health")) return mockResponse({ status: "healthy", adapters: {} });
    if (path.includes("/api/workspace")) return mockResponse({ name: "Test workspace", project_id: "default", project: "Test project" });
    if (path.includes("/api/projects")) return mockResponse({ projects: [] });
    if (path.includes("/api/profiles")) return mockResponse({ profiles: [] });
    if (path.includes("/api/suites")) return mockResponse({ suites: [] });
    if (path.includes("/api/schedules")) return mockResponse({ schedules: [] });
    if (path.includes("/api/config/raw")) return mockResponse({ config: { project: "Test project", schema_version: "1.0", source: { type: "mock" }, target: { type: "mock" }, scenarios: [{ id: scenario.id, category: scenario.category, prompt: "recall", expected: "blue" }] } });
    if (path.includes("/api/scenario-config")) return mockResponse({ scenarios: [scenario] });
    if (path.includes("/api/scenarios")) return mockResponse({ project: "Test project", count: 1, scenarios: [scenario] });
    if (path.includes("/api/runs/jobs")) return mockResponse({ jobs: [], total: 0, count: 0, has_more: false });
    return mockResponse({});
  });
}

describe("dashboard accessibility", () => {
  it("renders the live dashboard without axe violations", async () => {
    installApiMock();
    const { container } = render(<App />);

    await waitFor(() => expect(screen.getByText("1 enabled scenarios")).toBeInTheDocument());
    const results = await axe.run(container, { rules: { "color-contrast": { enabled: false } } });

    expect(results.violations).toEqual([]);
  });
});
