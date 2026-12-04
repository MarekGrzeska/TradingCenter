// The chart page: lightweight-charts and the shared drawing code, inside a WebView with no network. Everything it shows
// arrives as a message from the app (src/chart/bridge.ts) and everything it reports goes back the same way.
import { CandlestickSeries, createChart, type IChartApi, type ISeriesApi, type Time, type UTCTimestamp } from "lightweight-charts";
import { candlestickColors, mergeBar, mergeSeries, readChartColors, toCandlestick, type Bar } from "@tradingcenter/chart";
import type { FromPage, ToPage } from "../../src/chart/bridge.ts";

declare global {
  interface Window {
    ReactNativeWebView?: { postMessage(message: string): void };
  }
}

const say = (message: FromPage) => window.ReactNativeWebView?.postMessage(JSON.stringify(message));

const root = document.getElementById("chart");
if (root === null) throw new Error("the chart page has no #chart");

const colors = () => readChartColors();

const chart: IChartApi = createChart(root, {
  autoSize: true,
  layout: { background: { color: colors().surface }, textColor: colors().inkMuted, attributionLogo: false },
  grid: { vertLines: { color: colors().grid }, horzLines: { color: colors().grid } },
  rightPriceScale: { borderColor: colors().axis },
  timeScale: { borderColor: colors().axis, timeVisible: true, secondsVisible: false },
  crosshair: { mode: 0 },
});
const series: ISeriesApi<"Candlestick"> = chart.addSeries(CandlestickSeries, candlestickColors(colors()));

let bars: Bar[] = [];
let pending: Bar[] = [];

function draw(): void {
  series.setData(bars.map(toCandlestick));
}

function restyle(): void {
  const c = colors();
  chart.applyOptions({
    layout: { background: { color: c.surface }, textColor: c.inkMuted },
    grid: { vertLines: { color: c.grid }, horzLines: { color: c.grid } },
    rightPriceScale: { borderColor: c.axis },
    timeScale: { borderColor: c.axis },
  });
  series.applyOptions(candlestickColors(c));
}

function handle(message: ToPage): void {
  switch (message.kind) {
    case "theme":
      for (const [name, value] of Object.entries(message.vars)) document.documentElement.style.setProperty(name, value);
      restyle();
      return;
    case "snapshot":
      // A new snapshot replaces the series (also after a reconnect: the first message of one starts afresh).
      if (message.part === 0) pending = [];
      pending = pending.concat(message.bars);
      if (message.part === message.parts - 1) {
        bars = mergeSeries([], pending);
        pending = [];
        draw();
        chart.timeScale().fitContent();
      }
      return;
    case "bar":
      bars = mergeBar(bars, message.bar);
      series.update(toCandlestick(message.bar));
      return;
    case "older":
      bars = mergeSeries(bars, message.bars);
      draw();
      return;
    case "status":
    case "error":
      return;
  }
}

function receive(event: Event): void {
  const data = (event as MessageEvent<unknown>).data;
  if (typeof data !== "string") return;
  try {
    handle(JSON.parse(data) as ToPage);
  } catch {
    // A message the page cannot read is dropped: the app sends the next snapshot anyway.
  }
}
// iOS delivers to `window`, Android to `document`; the app is iOS only, and listening on both costs nothing.
window.addEventListener("message", receive);
document.addEventListener("message", receive);

chart.timeScale().subscribeVisibleLogicalRangeChange((logical) => {
  if (logical === null || bars.length === 0) return;
  const first = bars[0];
  const last = bars[bars.length - 1];
  if (first === undefined || last === undefined) return;
  const from = chart.timeScale().coordinateToTime(0) as UTCTimestamp | null;
  say({ kind: "range", from: Number(from ?? first.time), to: last.time });
  if (logical.from < 10) say({ kind: "older", before: first.time });
});

export type { Time };
say({ kind: "ready" });
