// The pocket's rules on the archive's wire shape: a probability is 0..1 until the one place that multiplies, a window the
// history does not reach is a reason, never a zero, and an event with no group is filed under a key that cannot be typed.
import type { components } from "../data/contract.polymarket.generated.ts";

type Schemas = components["schemas"];

export interface Outcome {
  id: number;
  name: string;
  price: number | null;
  priceAt: Date | null;
}

export interface Market {
  id: number;
  question: string;
  label: string | null;
  resolvedOutcome: string | null;
  outcomes: Outcome[];
}

export interface TrackedEvent {
  id: number;
  providerEventId: string;
  title: string;
  url: string;
  group: string | null;
  collection: { state: Schemas["CollectionOut"]["state"]; reason: string | null };
  markets: Market[];
}

export interface Group {
  id: number;
  name: string;
  eventCount: number;
}

export type WindowName = Schemas["WindowChange"]["window"];
export interface WindowChange {
  window: WindowName;
  change: number | null;
  unavailable: string | null;
}

const moment = (raw: string | null | undefined): Date | null => (raw === null || raw === undefined ? null : new Date(raw));

export function mapEvent(raw: Schemas["TrackedEventOut"]): TrackedEvent {
  return {
    id: raw.id,
    providerEventId: raw.provider_event_id,
    title: raw.title,
    url: raw.url,
    group: raw.group,
    collection: { state: raw.collection.state, reason: raw.collection.reason },
    markets: raw.markets.map((m) => ({
      id: m.id,
      question: m.question,
      label: m.label,
      resolvedOutcome: m.resolved_outcome,
      // The provider's order pairs an outcome with its token; it is kept, not sorted into something that reads better.
      outcomes: m.outcomes.map((o) => ({ id: o.id, name: o.name, price: o.price, priceAt: moment(o.price_at) })),
    })),
  };
}

export const mapGroup = (raw: Schemas["GroupOut"]): Group => ({ id: raw.id, name: raw.name, eventCount: raw.event_count });

// --- probability: the one multiplication by a hundred -------------------------------------------------------------------

export const STALE_AFTER_MS = 120_000;

export const formatProbability = (price: number | null): string => (price === null ? "—" : `${Math.round(price * 100)}%`);

/** Points, not percent: 0.60 to 0.62 is two points and also a rise of 3.3%. */
export function formatChange(change: number | null): string {
  if (change === null) return "—";
  const points = change * 100;
  return `${points > 0 ? "+" : points < 0 ? "-" : ""}${Math.abs(points).toFixed(1)} pp`;
}

/** A price with no moment cannot be dated, so it cannot be vouched for. */
export const isStale = (priceAt: Date | null, now: Date): boolean => priceAt === null || now.getTime() - priceAt.getTime() > STALE_AFTER_MS;

export function formatAge(at: Date | null, now: Date): string {
  if (at === null) return "brak ceny";
  const seconds = Math.max(0, Math.round((now.getTime() - at.getTime()) / 1000));
  if (seconds < 60) return "przed chwilą";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} min temu`;
  const hours = Math.floor(minutes / 60);
  return hours < 24 ? `${hours} h temu` : `${Math.floor(hours / 24)} d temu`;
}

const BANDS = [
  { from: 0, fill: "#c93a3a" },
  { from: 0.2, fill: "#ef7a2e" },
  { from: 0.4, fill: "#f5e05a" },
  { from: 0.6, fill: "#6ec96e" },
  { from: 0.8, fill: "#12855f" },
];

/** The colour of a probability's bar; none for no price (a colour would stand for a value nobody has). */
export function bandColor(price: number | null): string | null {
  if (price === null) return null;
  const p = Math.max(0, Math.min(1, price));
  return [...BANDS].reverse().find((b) => p >= b.from)?.fill ?? BANDS[0]!.fill;
}

// --- ordering: what a phone shows first --------------------------------------------------------------------------------

/** The outcome a market is read by: the provider's first, never the highest priced (a list that reorders under the thumb cannot be scanned). */
export const leadingOutcome = (market: Market): Outcome | undefined => market.outcomes[0];

/** Open over resolved, then the leading probability descending, then id; no price sorts last, absence is not a zero. */
export function marketsForDisplay(markets: Market[]): Market[] {
  return [...markets].sort((a, b) => {
    const resolved = Number(a.resolvedOutcome !== null) - Number(b.resolvedOutcome !== null);
    if (resolved !== 0) return resolved;
    const pa = leadingOutcome(a)?.price ?? null;
    const pb = leadingOutcome(b)?.price ?? null;
    if (pa !== null && pb !== null && pa !== pb) return pb - pa;
    if (pa !== null && pb === null) return -1;
    if (pa === null && pb !== null) return 1;
    return a.id - b.id;
  });
}

// --- groups: chips and sections ----------------------------------------------------------------------------------------

/** Not an empty string: a filter map keyed by "" is one typo away from meaning "everything". */
export const UNGROUPED = " ungrouped";
export const labelFor = (key: string): string => (key === UNGROUPED ? "Bez grupy" : key);
export const groupKeyOf = (event: TrackedEvent): string => event.group?.trim() || UNGROUPED;

const compareKeys = (a: string, b: string): number => (a === UNGROUPED ? (b === UNGROUPED ? 0 : 1) : b === UNGROUPED ? -1 : a.localeCompare(b, undefined, { sensitivity: "base" }));

/** Every group present in the data plus every one the archive knows, so a new category has a chip before anything is in it. */
export function groupKeys(events: TrackedEvent[], known: string[] = []): string[] {
  const keys = new Set<string>(known.map((n) => n.trim()).filter(Boolean));
  for (const event of events) keys.add(groupKeyOf(event));
  return [...keys].sort(compareKeys);
}

export interface Section {
  key: string;
  label: string;
  events: TrackedEvent[];
}

/** Absent in `enabled` means on: a group added while the phone was in a pocket shows up. */
export function sections(events: TrackedEvent[], enabled: Record<string, boolean>): Section[] {
  const byKey = new Map<string, TrackedEvent[]>();
  for (const event of events) {
    const key = groupKeyOf(event);
    if (enabled[key] === false) continue;
    byKey.set(key, [...(byKey.get(key) ?? []), event]);
  }
  return [...byKey.entries()]
    .sort(([a], [b]) => compareKeys(a, b))
    .map(([key, list]) => ({ key, label: labelFor(key), events: [...list].sort((a, b) => a.title.localeCompare(b.title, undefined, { sensitivity: "base" })) }));
}

/** A group renamed keeps its chip's on/off under the new name; a deleted one (`to` null) leaves nothing behind in storage. */
export function moveFilter(filters: Record<string, boolean>, from: string, to: string | null): Record<string, boolean> {
  const { [from]: kept, ...rest } = filters;
  return to === null || kept === undefined ? rest : { ...rest, [to]: kept };
}

/** A stored value that is not a map of booleans is dropped rather than trusted: it could hide every event with no way to say why. */
export function parseFilters(raw: string | null): Record<string, boolean> {
  try {
    const parsed: unknown = raw === null ? null : JSON.parse(raw);
    if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) return {};
    return Object.fromEntries(Object.entries(parsed).filter(([, v]) => typeof v === "boolean")) as Record<string, boolean>;
  } catch {
    return {};
  }
}
