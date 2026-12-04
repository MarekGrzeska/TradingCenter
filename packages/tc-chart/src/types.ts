/** What the chart and the data under it agree on: the candle, the interval names, and the two small shapes the window
 *  arithmetic takes. The terminal and the iPhone app's chart page both import it, so there is one definition. */

export const RESOLUTIONS = [
  "MINUTE",
  "MINUTE_5",
  "MINUTE_15",
  "MINUTE_30",
  "HOUR",
  "HOUR_4",
  "DAY",
  "WEEK",
] as const;

export type Resolution = (typeof RESOLUTIONS)[number];

/** One candle, in the one time representation: epoch seconds at the start of the period, which is what
 *  lightweight-charts indexes by. */
export interface Bar {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  /** null means "this source doesn't carry volume here" (e.g. the WebSocket feed), never zero. */
  volume: number | null;
  /** True while this bar is still being assembled from quotes and can still change. */
  forming: boolean;
}

/** A one-off request to show a fragment of a chart's time axis — epoch seconds, exactly one of the three shapes filled: a
 *  `from`/`to` range, an `around`/`bars` point, or `lastBars` alone. */
export interface ChartFocusRequest {
  from: number | null;
  to: number | null;
  around: number | null;
  bars: number | null;
  lastBars: number | null;
}

export interface BarsRange {
  from: number;
  to: number;
}
