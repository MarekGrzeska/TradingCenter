// The two directions of the bridge between the app and the chart page (design D2). JSON over `postMessage`, in the
// terminal's own vocabulary for what the market says (`snapshot`, `bar`, `status`, `error`) plus what the phone adds.
// This file is imported by both sides — the page's bundle and the React Native shell — and by nothing else, so one
// definition says what travels. The page makes no network call: everything it draws arrives here.
import type { Bar, ChartFocusRequest } from "@tradingcenter/chart";

/** One object the agent drew, in epoch seconds — the page draws it on the shared primitives and reports a tap on it. */
export type DrawingItem = {
  id: number;
  label: string | null;
  /** A palette token (`--color-drawing-2`); null lets the page pick one from the id. */
  color: string | null;
  /** Markdown read in the sheet; the page only marks that there is one. */
  note: string | null;
  geometry:
    | { kind: "level"; price: number; at: number | null }
    | { kind: "zone"; top: number; bottom: number; from: number | null; to: number | null }
    | { kind: "trendline"; a: { time: number; price: number }; b: { time: number; price: number } }
    /** A stretch of time with no price; `end` null is a single moment. */
    | { kind: "span"; start: number; end: number | null };
};

/** One indicator, computed and ready to draw: the catalogue's rendering rules beside the archive's numbers. */
export type IndicatorLayer = {
  key: string;
  color: string | null;
  pane: "price" | "own";
  style: "line" | "dots" | "histogram";
  range: [number, number] | null;
  levels: number[];
  autoscale: boolean;
  /** Series names and their labels, in the order the catalogue gives them. */
  lines: { key: string; label: string; style: "line" | "dots" | "histogram" | null }[];
  result: {
    lines: Record<string, (number | null)[]> | null;
    markers: { time: number; label: string; price: number | null }[] | null;
    zones: { from: number; to: number | null; top: number; bottom: number; direction: "bullish" | "bearish" | null }[] | null;
    levels: { from: number; price: number; label: string | null }[] | null;
  };
};

/** Snapshots bigger than this go in parts, so one message never stalls the bridge. */
export const SNAPSHOT_PART = 1000;

export type ConnectionState = "connecting" | "connected" | "reconnecting" | "closed";

/** App → page. */
export type ToPage =
  | { kind: "theme"; vars: Record<string, string> }
  /** The series as it stands. `part`/`parts` number the slices of a long one; the page draws on the last. */
  | { kind: "snapshot"; resolution: string; bars: Bar[]; part: number; parts: number }
  | { kind: "bar"; bar: Bar }
  | { kind: "older"; bars: Bar[] }
  /** Everything drawn on this instrument, whole: the page replaces what it had. */
  | { kind: "drawings"; items: DrawingItem[] }
  /** The computed indicators on one shared time axis, whole. */
  | { kind: "indicators"; times: number[]; layers: IndicatorLayer[] }
  /** The drawing picked out in the sheet; null stands the others back up. */
  | { kind: "select"; id: number | null }
  /** A one-off "show this fragment" (the agent's focus). */
  | { kind: "focus"; request: ChartFocusRequest }
  | { kind: "status"; state: ConnectionState }
  | { kind: "error"; message: string };

/** Page → app. */
export type FromPage =
  | { kind: "ready" }
  /** The span indicators should be computed over (the viewport widened by a margin); said again only when the view leaves it. */
  | { kind: "window"; from: number; to: number }
  /** The operator scrolled to the oldest bar held: the app may fetch earlier ones. */
  | { kind: "older"; before: number }
  /** A tap landed on a drawing. */
  | { kind: "tap"; drawingId: number };

/** One snapshot as the messages it travels in. */
export function snapshotMessages(resolution: string, bars: Bar[]): ToPage[] {
  const parts = Math.max(1, Math.ceil(bars.length / SNAPSHOT_PART));
  return Array.from({ length: parts }, (_, part) => ({
    kind: "snapshot" as const,
    resolution,
    bars: bars.slice(part * SNAPSHOT_PART, (part + 1) * SNAPSHOT_PART),
    part,
    parts,
  }));
}

export function parseFromPage(text: string): FromPage | null {
  try {
    const value = JSON.parse(text) as { kind?: unknown };
    return value !== null && typeof value === "object" && (value.kind === "ready" || value.kind === "window" || value.kind === "older" || value.kind === "tap") ? (value as FromPage) : null;
  } catch {
    return null;
  }
}
