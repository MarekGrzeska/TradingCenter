// The chart page's security rule, asserted on the very document the WebView loads: it may run its own script and nothing
// else, and may fetch nothing (spec ios-chart, "wyspa nie ma dostępu do sieci").
import { ISLAND_HTML } from "./islandHtml.generated.ts";

describe("chart page", () => {
  it("forbids every network request in its Content-Security-Policy", () => {
    const policy = /Content-Security-Policy" content="([^"]+)"/.exec(ISLAND_HTML)?.[1] ?? "";

    expect(policy).toContain("default-src 'none'");
    expect(policy).not.toMatch(/connect-src|https?:|wss?:|\*/);
  });

  it("carries the chart library and the page's script inline, with nothing to load", () => {
    expect(ISLAND_HTML).not.toMatch(/<script[^>]+src=/);
    expect(ISLAND_HTML).not.toMatch(/<link[^>]+href=/);
    expect(ISLAND_HTML).toContain('id="chart"');
  });
});

// The page's script run against a stand-in for the library: what arrives over the bridge is what gets drawn, and what the
// operator does on the page is what is reported back. (The real library needs a canvas; its behaviour is its own tests'.)
describe("chart page script", () => {
  type Listener = (event: { data: unknown }) => void;
  const posted: { kind: string; [k: string]: unknown }[] = [];
  let listeners: Listener[] = [];
  let click: ((p: { hoveredObjectId?: unknown }) => void) | null = null;
  const setData = jest.fn();
  const attachPrimitive = jest.fn();

  const fakeSeries = () => ({ setData, update: jest.fn(), attachPrimitive, detachPrimitive: jest.fn(), applyOptions: jest.fn(), createPriceLine: jest.fn() });
  const fakeChart = {
    addSeries: jest.fn(fakeSeries),
    removeSeries: jest.fn(),
    applyOptions: jest.fn(),
    subscribeClick: (fn: typeof click) => (click = fn),
    subscribeCrosshairMove: jest.fn(),
    timeScale: () => ({
      fitContent: jest.fn(),
      subscribeVisibleLogicalRangeChange: jest.fn(),
      getVisibleLogicalRange: () => ({ from: 0, to: 2 }),
      setVisibleLogicalRange: jest.fn(),
      setVisibleRange: jest.fn(),
    }),
  };

  beforeAll(() => {
    jest.doMock("lightweight-charts", () => ({
      createChart: () => fakeChart,
      createSeriesMarkers: () => ({ setMarkers: jest.fn() }),
      CandlestickSeries: "candles",
      LineSeries: "line",
      HistogramSeries: "histogram",
    }));
    const element = { style: {}, textContent: "" };
    const g = globalThis as Record<string, unknown>;
    g["document"] = { getElementById: () => element, documentElement: { style: { setProperty: jest.fn() } }, addEventListener: jest.fn() };
    g["window"] = {
      addEventListener: (_: string, fn: Listener) => listeners.push(fn),
      getComputedStyle: () => ({ getPropertyValue: () => "" }),
      ReactNativeWebView: { postMessage: (text: string) => posted.push(JSON.parse(text) as (typeof posted)[number]) },
    };
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    require("../../chart-island/src/main.ts");
  });

  const speak = (message: unknown) => listeners.forEach((fn) => fn({ data: JSON.stringify(message) }));
  const bar = (time: number) => ({ time, open: 1, high: 2, low: 0.5, close: 1.5, volume: null, forming: false });

  it("says it is ready, and draws the candles of a snapshot it is sent", () => {
    expect(posted[0]).toEqual({ kind: "ready" });

    speak({ kind: "snapshot", resolution: "MINUTE_5", bars: [bar(100), bar(400), bar(700)], part: 0, parts: 1 });

    expect(setData).toHaveBeenCalledWith(expect.arrayContaining([expect.objectContaining({ time: 400 })]));
    expect(posted.some((m) => m.kind === "window")).toBe(true);
  });

  it("replaces the series on a new snapshot, so one interval never mixes with another", () => {
    setData.mockClear();
    speak({ kind: "snapshot", resolution: "HOUR", bars: [bar(3600), bar(7200)], part: 0, parts: 1 });

    const drawn = setData.mock.calls.at(-1)?.[0] as { time: number }[];
    expect(drawn.map((b) => b.time)).toEqual([3600, 7200]);
  });

  it("draws the agent's drawings on primitives and reports a tap on one", () => {
    speak({ kind: "drawings", items: [{ id: 5, label: "R", color: null, geometry: { kind: "level", price: 1.2, at: null } }] });
    expect(attachPrimitive).toHaveBeenCalledTimes(1);

    click?.({ hoveredObjectId: "5" });
    click?.({});

    expect(posted.filter((m) => m.kind === "tap")).toEqual([{ kind: "tap", drawingId: 5 }]);
  });

  it("asks for older candles when a focus reaches back further than it holds", () => {
    speak({ kind: "focus", request: { from: 10, to: 50, around: null, bars: null, lastBars: null } });

    expect(posted.filter((m) => m.kind === "older")).toEqual([{ kind: "older", before: 3600 }]);
  });
});
