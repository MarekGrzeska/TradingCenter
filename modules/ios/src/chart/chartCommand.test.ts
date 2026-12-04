import type { AgentCommand } from "./chartCommand.ts";
import { planCommand } from "./chartCommand.ts";

const command = (over: Partial<AgentCommand>): AgentCommand => ({ sequence: 3, created_at: "2026-12-01T00:00:00Z", symbol: null, resolution: null, indicators: null, focus: null, ...over }) as AgentCommand;
const here = { symbol: "US100", resolution: "MINUTE_5" };
const held = [{ symbol: "US100", resolution: "MINUTE_5" }, { symbol: "BTCUSD", resolution: "HOUR" }];

describe("planCommand", () => {
  it("applies a pair the archive collects, with indicators and a focus", () => {
    const plan = planCommand(command({ symbol: "BTCUSD", resolution: "HOUR", indicators: [{ id: "rsi", params: { period: 14 }, color: null }], focus: { from: null, to: null, around: null, bars: null, last_bars: 80 } }), here, held);

    expect(plan).toMatchObject({ symbol: "BTCUSD", resolution: "HOUR", focus: { lastBars: 80 }, skipped: [] });
    expect(plan.selections).toHaveLength(1);
  });

  it("skips a pair the archive does not hold instead of showing an empty chart", () => {
    const plan = planCommand(command({ symbol: "GOLD" }), here, held);

    expect(plan.symbol).toBeNull();
    expect(plan.skipped[0]).toContain("GOLD");
  });

  it("waits on the pair half when the archive could not say, and still applies the rest", () => {
    const plan = planCommand(command({ symbol: "GOLD", indicators: [] }), here, null);

    expect(plan.symbol).toBeNull();
    expect(plan.selections).toEqual([]);
    expect(plan.skipped).toHaveLength(1);
  });
});
