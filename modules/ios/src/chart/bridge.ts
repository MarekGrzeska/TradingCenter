// The two directions of the bridge between the app and the chart page (design D2). JSON over `postMessage`, in the
// terminal's own vocabulary for what the market says (`snapshot`, `bar`, `status`, `error`) plus what the phone adds.
// This file is imported by both sides — the page's bundle and the React Native shell — and by nothing else, so one
// definition says what travels. The page makes no network call: everything it draws arrives here.
import type { Bar } from "@tradingcenter/chart";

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
  | { kind: "status"; state: ConnectionState }
  | { kind: "error"; message: string };

/** Page → app. */
export type FromPage =
  | { kind: "ready" }
  | { kind: "range"; from: number; to: number }
  /** The operator scrolled to the oldest bar held: the app may fetch earlier ones. */
  | { kind: "older"; before: number };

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
    return value !== null && typeof value === "object" && (value.kind === "ready" || value.kind === "range" || value.kind === "older") ? (value as FromPage) : null;
  } catch {
    return null;
  }
}
