import type { CanvasRenderingTarget2D } from "fancy-canvas";
import type {
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ITimeScaleApi,
  Logical,
  PrimitiveHoveredItem,
  PrimitivePaneViewZOrder,
  Time,
} from "lightweight-charts";

import {
  HIT_TOLERANCE,
  chipClearance,
  drawChip,
  strokeSpec,
  type Emphasis,
  type MarkOptions,
  type MarkPalette,
  type MarkWeight,
} from "./drawingStyle";
import { MarkPrimitive, type AxisEntry } from "./MarkPrimitive";

/** A stretch of time with no price, across the whole height of the pane; without `end`, one moment. */
export interface DrawnSpan {
  start: Time;
  end: Time | null;
  label?: string | null;
}

interface SpanRenderItem {
  xStart: number | null;
  /** Equal to `xStart` for a single moment, and for a span narrower than the pixel it lands in. */
  xEnd: number | null;
  color: string;
  label: string | null;
}

const FILL_ALPHA = 0.12;
/** Narrower than this a band is drawn as the line it already looks like, so a decision day on a weekly chart
 *  does not vanish into a sliver (`terminal-chart` spec, "Pas węższy niż świeca"). */
const MIN_BAND_PX = 2;

class SpanPaneRenderer implements IPrimitivePaneRenderer {
  private readonly items: readonly SpanRenderItem[];
  private readonly weight: MarkWeight;
  private readonly emphasis: Emphasis;
  private readonly palette: MarkPalette;

  constructor(source: SpanPrimitive) {
    this.items = source.renderItems();
    this.weight = source.markWeight;
    this.emphasis = source.emphasis;
    this.palette = source.palette;
  }

  draw(target: CanvasRenderingTarget2D): void {
    target.useBitmapCoordinateSpace((scope) => {
      const ctx = scope.context;
      const stroke = strokeSpec(this.weight, this.emphasis);
      const height = scope.bitmapSize.height;
      for (const item of this.items) {
        if (item.xStart === null || item.xEnd === null) continue;
        const xStart = item.xStart * scope.horizontalPixelRatio;
        const xEnd = item.xEnd * scope.horizontalPixelRatio;
        const band = xEnd - xStart >= MIN_BAND_PX * scope.horizontalPixelRatio;

        ctx.save();
        if (band) {
          ctx.globalAlpha = FILL_ALPHA * stroke.alpha;
          ctx.fillStyle = item.color;
          ctx.fillRect(xStart, 0, xEnd - xStart, height);
        }
        ctx.strokeStyle = item.color;
        ctx.setLineDash(stroke.dash);
        const edges = band ? [xStart, xEnd] : [xStart];
        if (stroke.halo > 0) {
          ctx.globalAlpha = 0.3;
          ctx.lineWidth = stroke.halo * scope.horizontalPixelRatio;
          for (const x of edges) verticalLine(ctx, x, height);
        }
        ctx.globalAlpha = stroke.alpha;
        // Thinner than a priced line: a span is context behind the candles, not a level to trade against.
        ctx.lineWidth = Math.max(stroke.lineWidth - 1, 1) * scope.horizontalPixelRatio;
        for (const x of edges) verticalLine(ctx, x, height);
        if (item.label) {
          drawChip(ctx, item.label, item.color, this.palette, {
            x: xStart,
            y: chipClearance(scope.verticalPixelRatio),
            ratio: scope.verticalPixelRatio,
            paneWidth: scope.bitmapSize.width,
          });
        }
        ctx.restore();
      }
    });
  }
}

/** Where a moment falls among the bars: its own bar's index, -1 before the first, `last + 1` after the last one ends.
 *  `timeToIndex(…, true)` answers a moment between bars with the next bar and one past the end with the last. */
function barHolding(timeScale: ITimeScaleApi<Time>, time: number): number | null {
  const found = timeScale.timeToIndex(time as Time, true);
  if (found === null) return null;
  const foundTime = barTime(timeScale, found);
  if (foundTime === null) return null;
  if (foundTime <= time) {
    if (foundTime === time) return found;
    // Past the newest bar's open: inside it while it lasts — today's 19:00 on a daily chart is today's candle.
    const length = barLength(timeScale, found);
    return length === null || time < foundTime + length ? found : found + 1;
  }
  return found - 1;
}

function barTime(timeScale: ITimeScaleApi<Time>, index: number): number | null {
  const x = timeScale.logicalToCoordinate(index as unknown as Logical);
  const time = x === null ? null : timeScale.coordinateToTime(x);
  return time === null ? null : (time as number);
}

/** The shortest of the last few gaps, so a weekend before the newest bar is not taken for its length. */
function barLength(timeScale: ITimeScaleApi<Time>, last: number): number | null {
  let shortest: number | null = null;
  for (let index = last; index > 0 && index > last - 5; index--) {
    const later = barTime(timeScale, index);
    const earlier = barTime(timeScale, index - 1);
    if (later === null || earlier === null) break;
    shortest = shortest === null ? later - earlier : Math.min(shortest, later - earlier);
  }
  return shortest;
}

function verticalLine(ctx: CanvasRenderingContext2D, x: number, height: number): void {
  ctx.beginPath();
  ctx.moveTo(x, 0);
  ctx.lineTo(x, height);
  ctx.stroke();
}

class SpanPaneView implements IPrimitivePaneView {
  private readonly source: SpanPrimitive;

  constructor(source: SpanPrimitive) {
    this.source = source;
  }

  /** Under the series, so the candles inside a span stay readable through it. */
  zOrder(): PrimitivePaneViewZOrder {
    return "bottom";
  }

  renderer(): IPrimitivePaneRenderer | null {
    return new SpanPaneRenderer(this.source);
  }
}

/** An operator's time spans, one colour per primitive the way the other drawings carry one each. */
export class SpanPrimitive extends MarkPrimitive<SpanRenderItem> {
  private spans: readonly DrawnSpan[] = [];
  private color: string;
  protected readonly views: readonly IPrimitivePaneView[] = [new SpanPaneView(this)];

  constructor(color: string, options: MarkOptions = {}) {
    super(options);
    this.color = color;
  }

  setSpans(spans: readonly DrawnSpan[]): void {
    this.spans = spans;
    this.repaint();
  }

  setColor(color: string): void {
    this.color = color;
    this.repaint();
  }

  /** On the `bottom` layer: the library hands a click to any object on a higher one first, so a level crossing
   *  a span is the level (`terminal-chart-objects` spec, "Poziom wewnątrz pasa") without a rule of our own. */
  hitTest(x: number): PrimitiveHoveredItem | null {
    const id = this.objectId;
    if (id === null) return null;
    for (const item of this.renderItems()) {
      if (item.xStart === null || item.xEnd === null) continue;
      if (x < item.xStart - HIT_TOLERANCE || x > item.xEnd + HIT_TOLERANCE) continue;
      return { externalId: id, zOrder: "bottom", cursorStyle: "pointer" };
    }
    return null;
  }

  renderItems(): SpanRenderItem[] {
    const chart = this.chart;
    if (!chart || !this.series) return [];
    const timeScale = chart.timeScale();
    const lastBar = timeScale.timeToIndex(Number.MAX_SAFE_INTEGER as Time, true);
    if (lastBar === null) return [];

    const items: SpanRenderItem[] = [];
    for (const span of this.spans) {
      const start = barHolding(timeScale, span.start as number);
      // The end is exclusive: a day from 00:00 to the next 00:00 is that day's candle, not the next one's too.
      const end = span.end === null ? start : barHolding(timeScale, (span.end as number) - 1);
      // Decided on bars, not coordinates: a span wholly outside the loaded history would land on its edge.
      if (start === null || end === null || end < 0 || start > lastBar) continue;
      const xStart = timeScale.logicalToCoordinate(Math.max(start, 0) as unknown as Logical);
      const xEnd = timeScale.logicalToCoordinate(Math.max(Math.min(end, lastBar), start, 0) as unknown as Logical);
      items.push({ xStart, xEnd, color: this.color, label: span.label ?? null });
    }
    return items;
  }

  /** No price, so nothing at the price axis (`terminal-chart` spec, "Pas dnia na wykresie godzinowym"). */
  protected axisEntries(): AxisEntry[] {
    return [];
  }
}
