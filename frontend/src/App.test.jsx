import { describe, expect, it } from "vitest";

import { formatNumber } from "./App";

describe("dashboard formatting", () => {
  it("formats integer and decimal metrics with a suffix", () => {
    expect(formatNumber(4, " checks")).toBe("4 checks");
    expect(formatNumber(0.42, "ms")).toBe("0.42ms");
  });

  it("uses zero for missing metrics", () => {
    expect(formatNumber(undefined, "%")).toBe("0%");
  });
});
