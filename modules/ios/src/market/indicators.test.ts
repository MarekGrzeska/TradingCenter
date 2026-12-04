import { memoryStorage } from "../storage.ts";
import { buildLayers, fillLabel, loadSelections, saveSelections, type CatalogueEntry, type IndicatorsOut } from "./indicators.ts";

const ema = {
  id: "ema",
  name: "EMA",
  aliases: [],
  group: "Trend",
  output: "lines",
  params: [{ name: "period", type: "int", default: 20, min: 1, max: 500 }],
  lines: [{ key: "ema", label: "EMA {period}", style: null }],
  render: { pane: "price", style: "line", scale: "price", autoscale: false, range: null, levels: [] },
  warmup_kind: "fixed",
} as unknown as CatalogueEntry;

const answer = (error: string | null): IndicatorsOut =>
  ({
    times: ["2026-12-01T10:00:00Z", "2026-12-01T10:05:00Z"],
    results: [{ id: "ema", params: { period: 20 }, settled: true, warmup_bars: 20, error, lines: { ema: [null, 21000] }, markers: null, zones: null, levels: null }],
  }) as unknown as IndicatorsOut;

describe("indicators", () => {
  it("joins the archive's numbers to the catalogue's rendering rules, with the label filled in", () => {
    const built = buildLayers([{ key: "k", id: "ema", params: { period: 20 }, color: "--color-accent" }], [ema], answer(null));

    expect(built.times).toEqual([1796119200, 1796119500]);
    expect(built.layers[0]).toMatchObject({ key: "k", pane: "price", color: "--color-accent", lines: [{ key: "ema", label: "EMA 20" }] });
    expect(built.failed).toEqual([]);
  });

  it("leaves out one the archive could not compute and names it", () => {
    const built = buildLayers([{ key: "k", id: "ema", params: {}, color: null }], [ema], answer("no series"));

    expect(built.layers).toEqual([]);
    expect(built.failed).toEqual(["EMA"]);
  });

  it("fills a template from the resolved params", () => {
    expect(fillLabel("BB {period}/{k}", { period: 20, k: 2 })).toBe("BB 20/2");
  });

  it("remembers the choice per instrument and reads nothing from a damaged store", async () => {
    const store = memoryStorage();
    await saveSelections(store, "US100", [{ key: "a", id: "ema", params: { period: 9 }, color: null }]);

    expect(await loadSelections(store, "US100")).toHaveLength(1);
    expect(await loadSelections(store, "BTCUSD")).toEqual([]);
    expect(await loadSelections(memoryStorage({ "tradingcenter.indicators.X": "{broken" }), "X")).toEqual([]);
  });
});
