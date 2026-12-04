import { editToPatch, toDrawing, type Drawing } from "./drawings.ts";

const wire = (geometry: unknown) => ({ id: 7, symbol: "US100", label: "R1", color: null, hidden: false, created_at: "2026-12-01T00:00:00Z", updated_at: "2026-12-01T00:00:00Z", geometry }) as Parameters<typeof toDrawing>[0];

describe("drawings", () => {
  it("maps the three shapes to epoch seconds and drops one it does not know", () => {
    expect(toDrawing(wire({ kind: "level", price: 21000, at: "2026-12-01T10:00:00Z" }))?.geometry).toEqual({ kind: "level", price: 21000, at: 1796119200 });
    expect(toDrawing(wire({ kind: "zone", top: 2, bottom: 1, from: null, to: null }))?.geometry).toEqual({ kind: "zone", top: 2, bottom: 1, from: null, to: null });
    expect(toDrawing(wire({ kind: "trendline", a: { time: "2026-12-01T10:00:00Z", price: 1 }, b: { time: "2026-12-01T11:00:00Z", price: 2 } }))?.geometry.kind).toBe("trendline");
    expect(toDrawing(wire({ kind: "fibonacci" }))).toBeNull();
  });

  const zone: Drawing = { id: 1, symbol: "US100", label: "strefa", color: null, hidden: false, geometry: { kind: "zone", top: 2, bottom: 1, from: null, to: null } };
  const level: Drawing = { ...zone, geometry: { kind: "level", price: 100, at: null }, label: null };

  it("sends only what changed, accepting a decimal comma", () => {
    expect(editToPatch(level, { price: "101,5" }, "")).toEqual({ ok: true, patch: { price: 101.5 } });
    expect(editToPatch(zone, { top: "2", bottom: "1" }, "nowa")).toEqual({ ok: true, patch: { label: "nowa" } });
  });

  it("refuses a field that is not a number and a zone turned upside down, before anything is sent", () => {
    expect(editToPatch(level, { price: "abc" }, "")).toMatchObject({ ok: false });
    expect(editToPatch(zone, { top: "1", bottom: "2" }, "strefa")).toMatchObject({ ok: false });
  });
});
