// The chart page: lightweight-charts and the shared drawing code, inside a WebView with no network. Everything it shows
// arrives as a message from the app (src/chart/bridge.ts) and everything it reports goes back the same way.
import {
  CandlestickSeries,
  createChart,
  createSeriesMarkers,
  HistogramSeries,
  LineSeries,
  type CandlestickData,
  type IChartApi,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  type SeriesType,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import {
  candlestickColors,
  drawingCaption,
  drawingColorFor,
  drawingColorFromToken,
  indicatorColorFromToken,
  indicatorLineColor,
  indicatorWindow,
  mergeBar,
  mergeSeries,
  nearestBarIndex,
  overlapsSeries,
  RayPrimitive,
  readChartColors,
  reachesBack,
  SpanPrimitive,
  toCandlestick,
  TrendlinePrimitive,
  windowStillCovers,
  ZonePrimitive,
  type Bar,
  type BarsRange,
  type ChartFocusRequest,
  type Emphasis,
  type MarkPalette,
  type Resolution,
} from "@tradingcenter/chart";
import type { DrawingItem, FromPage, IndicatorLayer, ToPage } from "../../src/chart/bridge.ts";

declare global {
  interface Window {
    ReactNativeWebView?: { postMessage(message: string): void };
  }
}

const say = (message: FromPage) => window.ReactNativeWebView?.postMessage(JSON.stringify(message));

const root = document.getElementById("chart");
const readout = document.getElementById("readout");
if (root === null || readout === null) throw new Error("the chart page has no #chart or #readout");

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
let resolution: Resolution = "MINUTE_5";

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
  drawDrawings();
  drawIndicators();
}

// ── drawings ────────────────────────────────────────────────────────────────────────────────────────────────────────
type DrawingPrimitive = RayPrimitive | ZonePrimitive | TrendlinePrimitive | SpanPrimitive;
const drawingPrimitives = new Map<number, DrawingPrimitive>();
let drawings: DrawingItem[] = [];
let selected: number | null = null;

function drawDrawings(): void {
  const c = colors();
  const palette: MarkPalette = { onFill: c.surface, support: c.up, resistance: c.down };
  const price = bars.length === 0 ? null : (bars[bars.length - 1]?.close ?? null);
  for (const primitive of drawingPrimitives.values()) series.detachPrimitive(primitive);
  drawingPrimitives.clear();

  for (const drawing of drawings) {
    const color = drawingColorFromToken(c, drawing.color) ?? drawingColorFor(drawing.id, c);
    const marks = { weight: "drawing" as const, objectId: String(drawing.id), palette };
    const geometry = drawing.geometry;
    const label = drawingCaption(drawing.label, drawing.note != null);
    let primitive: DrawingPrimitive;
    if (geometry.kind === "span") {
      const span = new SpanPrimitive(color, marks);
      span.setSpans([{ start: geometry.start as UTCTimestamp, end: geometry.end === null ? null : (geometry.end as UTCTimestamp), label }]);
      primitive = span;
    } else if (geometry.kind === "level") {
      const ray = new RayPrimitive(color, marks);
      // Epoch 0 when it has no start: the ray follows the left edge as older candles arrive.
      ray.setLevels([{ time: (geometry.at ?? 0) as UTCTimestamp, price: geometry.price, label }]);
      primitive = ray;
    } else if (geometry.kind === "zone") {
      const zoneColors = { bullish: color, bearish: color, neutral: color };
      const zone = new ZonePrimitive(zoneColors, marks);
      zone.setZones([
        {
          from: (geometry.from ?? 0) as UTCTimestamp,
          to: geometry.to === null ? null : (geometry.to as UTCTimestamp),
          top: geometry.top,
          bottom: geometry.bottom,
          direction: null,
          label,
        },
      ]);
      primitive = zone;
    } else {
      const line = new TrendlinePrimitive(color, marks);
      line.setLines([
        {
          from: geometry.a.time as UTCTimestamp,
          to: geometry.b.time as UTCTimestamp,
          fromPrice: geometry.a.price,
          toPrice: geometry.b.price,
          label,
          color: null,
        },
      ]);
      primitive = line;
    }
    primitive.setCurrentPrice(price);
    series.attachPrimitive(primitive);
    drawingPrimitives.set(drawing.id, primitive);
  }
  emphasise();
}

function emphasise(): void {
  for (const [id, primitive] of drawingPrimitives) {
    const emphasis: Emphasis = selected === null ? "normal" : id === selected ? "selected" : "dimmed";
    primitive.setEmphasis(emphasis);
  }
}

// ── indicators ──────────────────────────────────────────────────────────────────────────────────────────────────────
let indicatorTimes: number[] = [];
let layers: IndicatorLayer[] = [];
const indicatorSeries: ISeriesApi<SeriesType>[] = [];
const indicatorPrimitives: (RayPrimitive | ZonePrimitive)[] = [];
let markers: ISeriesMarkersPluginApi<Time> | null = null;

function clearIndicators(): void {
  for (const s of indicatorSeries) chart.removeSeries(s);
  indicatorSeries.length = 0;
  for (const p of indicatorPrimitives) series.detachPrimitive(p);
  indicatorPrimitives.length = 0;
  markers?.setMarkers([]);
}

function drawIndicators(): void {
  clearIndicators();
  const c = colors();
  const palette: MarkPalette = { onFill: c.surface, support: c.up, resistance: c.down };
  const allMarkers: { time: Time; position: "aboveBar"; color: string; shape: "circle"; text: string }[] = [];
  let ownPane = 0;

  layers.forEach((layer, index) => {
    const base = indicatorColorFromToken(c, layer.color) ?? indicatorLineColor(c, index);
    const pane = layer.pane === "own" ? (ownPane += 1) : 0;

    if (layer.result.lines !== null) {
      layer.lines.forEach((spec, lineIndex) => {
        const values = layer.result.lines?.[spec.key];
        if (values === undefined) return;
        const style = spec.style ?? layer.style;
        const color = lineIndex === 0 ? base : indicatorLineColor(c, index + lineIndex);
        const data = values.flatMap((value, i) => {
          const time = indicatorTimes[i];
          return value === null || time === undefined ? [] : [{ time: time as UTCTimestamp, value }];
        });
        const fixed = layer.range;
        const common = {
          priceLineVisible: false,
          lastValueVisible: false,
          title: lineIndex === 0 ? spec.label : "",
          autoscaleInfoProvider: layer.pane === "price" && !layer.autoscale ? () => null : fixed ? () => ({ priceRange: { minValue: fixed[0], maxValue: fixed[1] } }) : undefined,
        };
        const line =
          style === "histogram"
            ? chart.addSeries(HistogramSeries, { ...common, color }, pane)
            : chart.addSeries(LineSeries, { ...common, color, lineWidth: 2, lineVisible: style === "line", pointMarkersVisible: style === "dots", pointMarkersRadius: 2 }, pane);
        line.setData(data);
        indicatorSeries.push(line);
        if (lineIndex === 0) for (const level of layer.levels) line.createPriceLine({ price: level, color: c.axis, lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: "" });
      });
    }

    if (layer.result.zones !== null) {
      const zone = new ZonePrimitive({ bullish: c.up, bearish: c.down, neutral: base }, { weight: "indicator", palette });
      zone.setZones(layer.result.zones.map((z) => ({ from: z.from as UTCTimestamp, to: z.to === null ? null : (z.to as UTCTimestamp), top: z.top, bottom: z.bottom, direction: z.direction })));
      series.attachPrimitive(zone);
      indicatorPrimitives.push(zone);
    }
    if (layer.result.levels !== null) {
      const ray = new RayPrimitive(base, { weight: "indicator", palette });
      ray.setLevels(layer.result.levels.map((l) => ({ time: l.from as UTCTimestamp, price: l.price, label: l.label })));
      series.attachPrimitive(ray);
      indicatorPrimitives.push(ray);
    }
    for (const m of layer.result.markers ?? []) allMarkers.push({ time: m.time as UTCTimestamp, position: "aboveBar", color: base, shape: "circle", text: m.label });
  });

  markers ??= createSeriesMarkers(series, []);
  markers.setMarkers(allMarkers.sort((a, b) => Number(a.time) - Number(b.time)));
}

// ── focus, window, paging ───────────────────────────────────────────────────────────────────────────────────────────
let pendingFocus: ChartFocusRequest | null = null;
let focusAttempts = 0;
let reportedWindow: BarsRange | null = null;
const MAX_FOCUS_PAGES = 20;

function applyFocus(focus: ChartFocusRequest): void {
  const timeScale = chart.timeScale();
  if (focus.lastBars !== null) {
    const shown = Math.min(focus.lastBars, bars.length);
    timeScale.setVisibleLogicalRange({ from: bars.length - shown, to: bars.length - 1 });
  } else if (focus.from !== null && focus.to !== null) {
    timeScale.setVisibleRange({ from: focus.from as Time, to: focus.to as Time });
  } else if (focus.around !== null && focus.bars !== null) {
    const index = nearestBarIndex(bars, focus.around);
    const from = index - Math.floor(focus.bars / 2);
    timeScale.setVisibleLogicalRange({ from, to: from + focus.bars - 1 });
  }
}

function pursueFocus(): void {
  const focus = pendingFocus;
  if (focus === null || bars.length === 0) return;
  if (reachesBack(bars, focus) || focusAttempts >= MAX_FOCUS_PAGES) {
    pendingFocus = null;
    if (overlapsSeries(bars, focus)) applyFocus(focus);
    reportWindow();
    return;
  }
  focusAttempts += 1;
  const first = bars[0];
  if (first !== undefined) say({ kind: "older", before: first.time });
}

function reportWindow(): void {
  const next = indicatorWindow(bars, chart.timeScale().getVisibleLogicalRange(), resolution);
  if (next === null) return;
  if (reportedWindow !== null && windowStillCovers(reportedWindow, bars, chart.timeScale().getVisibleLogicalRange())) return;
  reportedWindow = next;
  say({ kind: "window", from: next.from, to: next.to });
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
        resolution = message.resolution as Resolution;
        bars = mergeSeries([], pending);
        pending = [];
        reportedWindow = null;
        draw();
        chart.timeScale().fitContent();
        drawDrawings();
        reportWindow();
        pursueFocus();
      }
      return;
    case "bar":
      bars = mergeBar(bars, message.bar);
      series.update(toCandlestick(message.bar));
      for (const primitive of drawingPrimitives.values()) primitive.setCurrentPrice(message.bar.close);
      return;
    case "older":
      bars = mergeSeries(bars, message.bars);
      draw();
      reportWindow();
      pursueFocus();
      return;
    case "drawings":
      drawings = message.items;
      drawDrawings();
      return;
    case "select":
      selected = message.id;
      emphasise();
      return;
    case "indicators":
      indicatorTimes = message.times;
      layers = message.layers;
      drawIndicators();
      return;
    case "focus":
      pendingFocus = message.request;
      focusAttempts = 0;
      pursueFocus();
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
  reportWindow();
  const first = bars[0];
  if (first !== undefined && logical.from < 10 && pendingFocus === null) say({ kind: "older", before: first.time });
});

// A tap on a drawing: the primitives report their own id through the library's hit test.
chart.subscribeClick((param) => {
  const id = Number(param.hoveredObjectId);
  if (param.hoveredObjectId !== undefined && Number.isFinite(id)) say({ kind: "tap", drawingId: id });
});

// The crosshair comes up on a long press; its candle is read out in the corner.
const fmt = (n: number) => n.toLocaleString("en-US", { maximumFractionDigits: 5 });
chart.subscribeCrosshairMove((param) => {
  const candle = param.time === undefined ? undefined : (param.seriesData.get(series) as CandlestickData<Time> | undefined);
  if (candle === undefined) {
    readout.style.display = "none";
    return;
  }
  const when = new Date(Number(param.time) * 1000).toISOString().replace("T", " ").slice(0, 16);
  readout.textContent = `${when}  O ${fmt(candle.open)}  H ${fmt(candle.high)}  L ${fmt(candle.low)}  C ${fmt(candle.close)}`;
  readout.style.display = "block";
});

say({ kind: "ready" });
