import { formatPnl } from "./format.ts";

describe("formatPnl", () => {
  it("signs a profit and a loss in words as well as in colour, and shows a missing value as a dash", () => {
    expect(formatPnl(12.5, "USD")).toMatch(/^\+/);
    expect(formatPnl(-3, "USD")).toMatch(/^−/);
    expect(formatPnl(null, null)).toBe("—");
  });
});
