import { bandColor, formatChange, formatProbability, groupKeys, marketsForDisplay, moveFilter, parseFilters, sections, UNGROUPED, type Market, type TrackedEvent } from "./model.ts";

const market = (id: number, price: number | null, resolved: string | null = null): Market => ({ id, question: `q${id}`, label: null, resolvedOutcome: resolved, outcomes: [{ id: id * 10, name: "Tak", price, priceAt: null }] });
const event = (id: number, title: string, group: string | null): TrackedEvent => ({ id, providerEventId: `e${id}`, title, url: "", group, collection: { state: "collecting", reason: null }, markets: [] });

describe("polymarket model", () => {
  it("multiplies a probability once and calls a change points, never percent", () => {
    expect(formatProbability(0.625)).toBe("63%");
    expect(formatProbability(null)).toBe("—");
    expect(formatChange(0.021)).toBe("+2.1 pp");
    expect(formatChange(-0.5)).toBe("-50.0 pp");
    expect(formatChange(null)).toBe("—");
    expect(bandColor(null)).toBeNull();
  });

  it("carries a group's on/off over a rename and forgets a deleted group", () => {
    expect(moveFilter({ Wybory: false, Fed: true }, "Wybory", "Wybory USA")).toEqual({ "Wybory USA": false, Fed: true });
    expect(moveFilter({ Wybory: false, Fed: true }, "Wybory", null)).toEqual({ Fed: true });
    expect(moveFilter({ Fed: true }, "Wybory", "Wybory USA")).toEqual({ Fed: true });
  });

  it("orders open markets by their leading price, resolved and unpriced last", () => {
    const order = marketsForDisplay([market(1, null), market(2, 0.3), market(3, 0.9, "Tak"), market(4, 0.7)]).map((m) => m.id);

    expect(order).toEqual([4, 2, 1, 3]);
  });

  it("files an event with no group under a key that cannot be typed, last, and hides a switched-off group", () => {
    const events = [event(1, "B", null), event(2, "A", "Fed"), event(3, "C", "Fed")];

    expect(groupKeys(events, ["Wybory"])).toEqual(["Fed", "Wybory", UNGROUPED]);
    expect(sections(events, { Fed: false }).map((s) => s.key)).toEqual([UNGROUPED]);
    expect(sections(events, {}).map((s) => s.events.map((e) => e.title))).toEqual([["A", "C"], ["B"]]);
  });

  it("drops a stored filter that is not a map of booleans", () => {
    expect(parseFilters('{"Fed":false,"x":1}')).toEqual({ Fed: false });
    expect(parseFilters("[1]")).toEqual({});
    expect(parseFilters("{nope")).toEqual({});
    expect(parseFilters(null)).toEqual({});
  });
});
