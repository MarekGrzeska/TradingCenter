import { describe, expect, it, vi } from "vitest";
import type { CanvasRenderingTarget2D } from "fancy-canvas";
import type { IChartApi, ISeriesApi, SeriesAttachedParameter, SeriesType, Time } from "lightweight-charts";
import { SpanPrimitive, type DrawnSpan } from "./SpanPrimitive";
import { drawingCaption } from "./drawingStyle";

function fakeContext() {
  return {
    save: vi.fn(),
    restore: vi.fn(),
    fillRect: vi.fn(),
    fillText: vi.fn(),
    measureText: vi.fn((text: string) => ({ width: text.length * 6 })),
    setLineDash: vi.fn(),
    beginPath: vi.fn(),
    moveTo: vi.fn(),
    lineTo: vi.fn(),
    stroke: vi.fn(),
    fillStyle: "",
    strokeStyle: "",
    lineWidth: 0,
    font: "",
    textBaseline: "",
    globalAlpha: 1,
  };
}

function draw(primitive: SpanPrimitive) {
  const ctx = fakeContext();
  const target = {
    useBitmapCoordinateSpace: <T>(f: (scope: unknown) => T) =>
      f({
        context: ctx,
        bitmapSize: { width: 1000, height: 300 },
        horizontalPixelRatio: 1,
        verticalPixelRatio: 1,
      }),
  } as unknown as CanvasRenderingTarget2D;
  primitive.paneViews()[0]!.renderer()!.draw(target);
  return ctx;
}

/** Bars every 100 s from 100 to 1000, one pixel per second; `timeToIndex` answers an instant between bars with the
 *  next bar and one past the end with the last, the way lightweight-charts does. */
function attach(primitive: SpanPrimitive) {
  const chart = {
    timeScale: () => ({
      timeToIndex: (t: Time) => Math.min(Math.max(Math.ceil((t as number) / 100) - 1, 0), 9),
      logicalToCoordinate: (index: number) => (index + 1) * 100,
      coordinateToTime: (x: number) => x,
    }),
  } as unknown as IChartApi;
  const series = { priceToCoordinate: (p: number) => p } as unknown as ISeriesApi<SeriesType, Time>;
  primitive.attached({ chart, series, requestUpdate: () => {} } as unknown as SeriesAttachedParameter<Time>);
}

function span(primitive: SpanPrimitive, ...spans: DrawnSpan[]): SpanPrimitive {
  attach(primitive);
  primitive.setSpans(spans);
  return primitive;
}

describe("SpanPrimitive", () => {
  it("fills the whole height between its two moments and edges both", () => {
    const ctx = draw(span(new SpanPrimitive("#36c", { weight: "drawing" }), { start: 200 as Time, end: 450 as Time }));

    expect(ctx.fillRect).toHaveBeenCalledWith(200, 0, 200, 300);
    expect(ctx.moveTo.mock.calls).toEqual([[200, 0], [400, 0]]);
  });

  it("ends before the candle its end opens, so a whole day is that day's candle alone", () => {
    const ctx = draw(span(new SpanPrimitive("#36c", { weight: "drawing" }), { start: 300 as Time, end: 400 as Time }));

    expect(ctx.fillRect).not.toHaveBeenCalled();
    expect(ctx.moveTo.mock.calls).toEqual([[300, 0]]);
  });

  it("puts a moment inside the newest candle in that candle", () => {
    const ctx = draw(span(new SpanPrimitive("#36c", { weight: "drawing" }), { start: 1050 as Time, end: null }));

    expect(ctx.moveTo.mock.calls).toEqual([[1000, 0]]);
  });

  it("draws from the first candle a span that began before the loaded history", () => {
    const ctx = draw(span(new SpanPrimitive("#36c", { weight: "drawing" }), { start: 10 as Time, end: 250 as Time }));

    expect(ctx.fillRect).toHaveBeenCalledWith(100, 0, 100, 300);
  });

  it("draws a single moment as one vertical line and no band", () => {
    const ctx = draw(span(new SpanPrimitive("#36c", { weight: "drawing" }), { start: 300 as Time, end: null }));

    expect(ctx.fillRect).not.toHaveBeenCalled();
    expect(ctx.moveTo.mock.calls).toEqual([[300, 0]]);
  });

  it("keeps a span narrower than one candle as a line in that candle", () => {
    // 14:30 to 15:00 on a chart whose candles are wider: both ends land on the same bar.
    const ctx = draw(span(new SpanPrimitive("#36c", { weight: "drawing" }), { start: 310 as Time, end: 330 as Time }));

    expect(ctx.fillRect).not.toHaveBeenCalled();
    expect(ctx.moveTo.mock.calls).toEqual([[300, 0]]);
  });

  it("puts a moment between bars in the candle holding it, not the next one", () => {
    const ctx = draw(span(new SpanPrimitive("#36c", { weight: "drawing" }), { start: 390 as Time, end: null }));

    expect(ctx.moveTo.mock.calls).toEqual([[300, 0]]);
  });

  it("is not drawn at the edge when it lies wholly outside the loaded history", () => {
    const primitive = span(new SpanPrimitive("#36c"), { start: 10 as Time, end: 50 as Time }, { start: 2000 as Time, end: null });

    expect(primitive.renderItems()).toEqual([]);
  });

  it("puts its caption at the top of the pane and announces nothing at the price axis", () => {
    const primitive = span(new SpanPrimitive("#36c", { weight: "drawing", objectId: "7" }), {
      start: 200 as Time,
      end: 400 as Time,
      label: "FOMC",
    });
    const ctx = draw(primitive);

    expect(ctx.fillText).toHaveBeenCalledWith("FOMC", expect.any(Number), expect.any(Number));
    expect(ctx.fillText.mock.calls[0]![2]).toBeGreaterThan(0);
    expect(primitive.priceAxisViews()).toEqual([]);
  });

  it("is hit anywhere across its width, on the bottom layer, so a priced object over it wins", () => {
    const primitive = span(new SpanPrimitive("#36c", { weight: "drawing", objectId: "7" }), { start: 200 as Time, end: 450 as Time });

    expect(primitive.hitTest(300)).toEqual({ externalId: "7", zOrder: "bottom", cursorStyle: "pointer" });
    expect(primitive.hitTest(600)).toBeNull();
    expect(primitive.paneViews()[0]!.zOrder?.()).toBe("bottom");
  });

  it("asks for a repaint when its spans change, since with the market closed nothing else would", () => {
    const primitive = new SpanPrimitive("#36c");
    const requestUpdate = vi.fn();
    primitive.attached({ chart: {}, series: {}, requestUpdate } as unknown as SeriesAttachedParameter<Time>);

    primitive.setSpans([{ start: 200 as Time, end: null }]);

    expect(requestUpdate).toHaveBeenCalledOnce();
  });

  it("is not clickable when it is an indicator's rather than the operator's", () => {
    expect(span(new SpanPrimitive("#36c"), { start: 200 as Time, end: 400 as Time }).hitTest(300)).toBeNull();
  });
});

describe("drawingCaption", () => {
  it("marks a drawing that carries a note, in the label's place when it has none", () => {
    expect(drawingCaption("CPI", true)).toBe("CPI ¶");
    expect(drawingCaption(null, true)).toBe("¶");
    expect(drawingCaption("CPI", false)).toBe("CPI");
    expect(drawingCaption(null, false)).toBeNull();
  });
});
