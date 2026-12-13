/** How the two tabs order and narrow what they list: strategies in sections by the key the operator picks, sorted and
 *  filtered by their labels; runs by a column picked and by the filters above them. */

import { RESOLUTION_SECONDS } from "@tradingcenter/chart";
import type { Resolution } from "../data/types";
import { formatInstant } from "../ui/formatTime";
import { interval } from "./present";
import type { Origin, RunItem, StrategyItem, StrategyStatus } from "./strategiesApi";

const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** The name without the "US100 M5 — " its card already says; a name that is nothing else stays whole. */
export function shortName(item: StrategyItem): string {
  const prefix = new RegExp(`^${escape(item.symbol)}\\s+${escape(interval(item.timeframe))}\\s*[—–-]\\s*`, "i");
  const rest = item.name.replace(prefix, "");
  return rest === "" ? item.name : rest;
}

const seconds = (timeframe: string) => RESOLUTION_SECONDS[timeframe as Resolution] ?? Number.MAX_SAFE_INTEGER;
const folded = (text: string) => text.trim().toLocaleLowerCase("pl");
const named = (name: string, query: string) => folded(name).includes(folded(query));

/** The intervals the strategies are written for, from the shortest — what an interval filter offers. */
export function timeframesOf(items: readonly StrategyItem[]): string[] {
  return [...new Set(items.map((item) => item.timeframe))].sort((a, b) => seconds(a) - seconds(b));
}

/** In the order the operator walks a strategy through, which is also the order of their sections. */
export const STATUSES: readonly StrategyStatus[] = ["new", "research", "watch", "candidate", "demo", "live", "rejected"];

export const STATUS_LABEL: Record<StrategyStatus, string> = {
  new: "nowa",
  research: "badanie",
  watch: "obserwacja",
  candidate: "kandydatka",
  demo: "demo",
  live: "na żywo",
  rejected: "odrzucona",
};

export const ORIGINS: readonly Origin[] = ["operator", "agent", "automation"];

export const ORIGIN_LABEL: Record<Origin, string> = { operator: "operator", agent: "agent", automation: "automatyzacja" };

/** Every group in use, one spelling per group whatever the case, from A. */
export function groupsOf(items: readonly StrategyItem[]): string[] {
  const groups = new Map<string, string>();
  for (const item of items) if (item.group !== null && !groups.has(folded(item.group))) groups.set(folded(item.group), item.group);
  return [...groups.values()].sort((a, b) => a.localeCompare(b, "pl"));
}

export function tagsOf(items: readonly StrategyItem[]): string[] {
  return [...new Set(items.flatMap((item) => item.tags))].sort((a, b) => a.localeCompare(b, "pl"));
}

export function symbolsOf(items: readonly StrategyItem[]): string[] {
  return [...new Set(items.map((item) => item.symbol))].sort();
}

/** What narrows the list; an empty value narrows nothing. */
export interface StrategyFilter {
  query: string;
  status: StrategyStatus | "";
  tag: string;
  origin: Origin | "";
  group: string;
  symbol: string;
  timeframe: string;
  /** Rejected strategies are hidden unless shown, or asked for by status. */
  showRejected: boolean;
}

export const NO_STRATEGY_FILTER: StrategyFilter = {
  query: "",
  status: "",
  tag: "",
  origin: "",
  group: "",
  symbol: "",
  timeframe: "",
  showRejected: false,
};

function passes(item: StrategyItem, filter: StrategyFilter): boolean {
  return (
    named(item.name, filter.query) &&
    (filter.status === "" || item.status === filter.status) &&
    (filter.tag === "" || item.tags.includes(filter.tag)) &&
    (filter.origin === "" || item.origin === filter.origin) &&
    (filter.group === "" || (item.group !== null && folded(item.group) === folded(filter.group))) &&
    (filter.symbol === "" || item.symbol === filter.symbol) &&
    (filter.timeframe === "" || item.timeframe === filter.timeframe)
  );
}

const hiding = (filter: StrategyFilter) => !filter.showRejected && filter.status !== "rejected";

/** The strategies every filter keeps, and how many rejected ones would have been kept but are hidden. */
export function filterStrategies(items: readonly StrategyItem[], filter: StrategyFilter): { shown: StrategyItem[]; hiddenRejected: number } {
  const kept = items.filter((item) => passes(item, filter));
  if (!hiding(filter)) return { shown: kept, hiddenRejected: 0 };
  const shown = kept.filter((item) => item.status !== "rejected");
  return { shown, hiddenRejected: kept.length - shown.length };
}

/** The filters in force, in words — what an empty result names instead of showing nothing. */
export function activeFilters(filter: StrategyFilter): string[] {
  return [
    filter.query.trim() !== "" && `nazwa „${filter.query.trim()}”`,
    filter.status !== "" && `stan ${STATUS_LABEL[filter.status]}`,
    filter.tag !== "" && `tag „${filter.tag}”`,
    filter.origin !== "" && `pochodzenie ${ORIGIN_LABEL[filter.origin]}`,
    filter.group !== "" && `grupa „${filter.group}”`,
    filter.symbol !== "" && `instrument ${filter.symbol}`,
    filter.timeframe !== "" && `interwał ${interval(filter.timeframe)}`,
  ].filter((said): said is string => said !== false);
}

export type SectionKey = "none" | "group" | "status" | "symbol" | "timeframe" | "origin" | "tag";

export const SECTION_LABEL: Record<SectionKey, string> = {
  none: "bez podziału",
  group: "grupa",
  status: "stan",
  symbol: "instrument",
  timeframe: "interwał",
  origin: "pochodzenie",
  tag: "tag",
};

export type StrategySortKey = "created" | "changed" | "name" | "trials" | "result";

export interface StrategySort {
  key: StrategySortKey;
  descending: boolean;
}

export const STRATEGY_SORT_LABEL: Record<StrategySortKey, string> = {
  created: "data założenia",
  changed: "ostatnia zmiana",
  name: "nazwa",
  trials: "liczba prób",
  result: "zwrot roczny",
};

export type SectionOrder = "name" | "count" | "recent";

export const SECTION_ORDER_LABEL: Record<SectionOrder, string> = {
  name: "według nazwy",
  count: "według liczby strategii",
  recent: "według najnowszej zmiany",
};

export interface StrategySection {
  /** Stable across reads, so a collapsed section stays collapsed. */
  key: string;
  label: string;
  /** The section of strategies with no value for the key: no group, no tags. */
  empty: boolean;
  strategies: { item: StrategyItem; shortName: string }[];
}

const NO_VALUE = "\u0000";

function sectionsOf(item: StrategyItem, by: SectionKey): string[] {
  switch (by) {
    case "none":
      return [""];
    case "group":
      return [item.group === null ? NO_VALUE : folded(item.group)];
    case "status":
      return [item.status];
    case "symbol":
      return [item.symbol];
    case "timeframe":
      return [item.timeframe];
    case "origin":
      return [item.origin];
    case "tag":
      return item.tags.length === 0 ? [NO_VALUE] : item.tags;
  }
}

function labelOf(key: string, by: SectionKey, first: StrategyItem): string {
  if (key === NO_VALUE) return by === "tag" ? "bez tagów" : "bez grupy";
  switch (by) {
    case "group":
      return first.group ?? "";
    case "status":
      return STATUS_LABEL[key as StrategyStatus];
    case "timeframe":
      return interval(key);
    case "origin":
      return ORIGIN_LABEL[key as Origin];
    default:
      return key;
  }
}

/** A strategy with nothing in the column goes last whichever way it is turned; ties fall to the newest id. */
function compareStrategies(sort: StrategySort): (a: StrategyItem, b: StrategyItem) => number {
  const value = (item: StrategyItem): number | string | null => {
    switch (sort.key) {
      case "created":
        return item.createdAt.getTime();
      case "changed":
        return item.changedAt.getTime();
      case "name":
        return item.name;
      case "trials":
        return item.trials;
      case "result":
        return item.latestRun?.annualReturnPct ?? null;
    }
  };
  const sign = sort.descending ? -1 : 1;
  return (a, b) => {
    const x = value(a);
    const y = value(b);
    if (x === null || y === null) return x === y ? b.id - a.id : x === null ? 1 : -1;
    const order = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "pl");
    return order === 0 ? b.id - a.id : sign * order;
  };
}

function compareSections(by: SectionKey, order: SectionOrder): (a: StrategySection, b: StrategySection) => number {
  const recent = (s: StrategySection) => Math.max(...s.strategies.map(({ item }) => item.changedAt.getTime()));
  const byName = (a: StrategySection, b: StrategySection) => {
    if (by === "status") return STATUSES.indexOf(a.key as StrategyStatus) - STATUSES.indexOf(b.key as StrategyStatus);
    if (by === "origin") return ORIGINS.indexOf(a.key as Origin) - ORIGINS.indexOf(b.key as Origin);
    if (by === "timeframe") return seconds(a.key) - seconds(b.key);
    return a.label.localeCompare(b.label, "pl");
  };
  return (a, b) => {
    if (a.empty !== b.empty) return a.empty ? 1 : -1;
    const first =
      order === "count" ? b.strategies.length - a.strategies.length : order === "recent" ? recent(b) - recent(a) : 0;
    return first !== 0 ? first : byName(a, b);
  };
}

/** Sections by the key chosen — a strategy with several tags stands in each of theirs — sorted inside and among
 *  themselves; the section of strategies with no value stands last. */
export function sectionStrategies(
  items: readonly StrategyItem[],
  by: SectionKey,
  sort: StrategySort,
  order: SectionOrder,
): StrategySection[] {
  const sections = new Map<string, StrategySection>();
  for (const item of items) {
    for (const key of sectionsOf(item, by)) {
      const section = sections.get(key) ?? { key, label: labelOf(key, by, item), empty: key === NO_VALUE, strategies: [] };
      section.strategies.push({ item, shortName: shortName(item) });
      sections.set(key, section);
    }
  }
  const compare = compareStrategies(sort);
  for (const section of sections.values()) section.strategies.sort((a, b) => compare(a.item, b.item));
  return [...sections.values()].sort(compareSections(by, order));
}

/** "1 próba", "3 próby", "5 prób". */
export function trials(count: number): string {
  const few = count % 10 >= 2 && count % 10 <= 4 && (count % 100 < 12 || count % 100 > 14);
  return `${count} ${count === 1 ? "próba" : few ? "próby" : "prób"}`;
}

export type RunSortKey =
  | "id"
  | "strategy"
  | "status"
  | "revision"
  | "from"
  | "requestedBy"
  | "trades"
  | "returnPct"
  | "annualReturnPct"
  | "totalR"
  | "expectancyR"
  | "maxDrawdownR"
  | "sharpe";

export interface RunSort {
  key: RunSortKey;
  descending: boolean;
}

/** Numbers start from the largest, words from A; a second click turns it. */
export function nextSort(current: RunSort | null, key: RunSortKey): RunSort {
  if (current?.key === key) return { key, descending: !current.descending };
  return { key, descending: !["strategy", "status", "requestedBy"].includes(key) };
}

function valueOf(run: RunItem, key: RunSortKey, names: ReadonlyMap<number, string>): number | string | null {
  switch (key) {
    case "id":
      return run.id;
    case "strategy":
      return names.get(run.strategyId) ?? null;
    case "status":
      return run.status;
    case "revision":
      return run.revision;
    case "from":
      return run.from.getTime();
    case "requestedBy":
      return run.requestedBy;
    default:
      return run.headline?.[key] ?? null;
  }
}

/** A run with nothing in the column goes last whichever way the column is turned — a dash is not a small number. */
export function sortRuns(runs: readonly RunItem[], sort: RunSort | null, names: ReadonlyMap<number, string> = new Map()): RunItem[] {
  if (sort === null) return [...runs];
  const sign = sort.descending ? -1 : 1;
  return [...runs].sort((a, b) => {
    const x = valueOf(a, sort.key, names);
    const y = valueOf(b, sort.key, names);
    if (x === null || y === null) return x === y ? b.id - a.id : x === null ? 1 : -1;
    const order = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "pl");
    return order === 0 ? b.id - a.id : sign * order;
  });
}

/** What the operator typed above the runs, as typed: an empty field narrows nothing. Days are `<input type="date">`'s,
 *  percent is in percent. */
export interface RunFilter {
  name: string;
  timeframe: string;
  /** The labels of the run's strategy. */
  group: string;
  status: string;
  tag: string;
  from: string;
  to: string;
  minTrades: string;
  minAnnualReturnPct: string;
  minSharpe: string;
}

export const NO_RUN_FILTER: RunFilter = {
  name: "",
  timeframe: "",
  group: "",
  status: "",
  tag: "",
  from: "",
  to: "",
  minTrades: "",
  minAnnualReturnPct: "",
  minSharpe: "",
};

export const runFilterActive = (filter: RunFilter) => Object.values(filter).some((value) => value.trim() !== "");

/** A Polish decimal comma is a decimal; anything that is not a number narrows nothing rather than everything. */
function threshold(typed: string): number | null {
  const value = Number(typed.trim().replace(",", "."));
  return typed.trim() === "" || !Number.isFinite(value) ? null : value;
}

const day = (d: Date) => formatInstant(d.getTime() / 1000).slice(0, 10);

/** Runs whose strategy matches by name, interval and labels, whose tested range lies within the days given, and whose results
 *  reach every minimum given — a run with no number in a column a minimum is set on does not reach it. */
export function filterRuns(runs: readonly RunItem[], filter: RunFilter, strategies: readonly StrategyItem[]): RunItem[] {
  const byId = new Map(strategies.map((s) => [s.id, s]));
  const minTrades = threshold(filter.minTrades);
  const minAnnual = threshold(filter.minAnnualReturnPct);
  const minSharpe = threshold(filter.minSharpe);
  const reaches = (value: number | null | undefined, min: number | null) => min === null || (value != null && value >= min);
  return runs.filter((run) => {
    const strategy = byId.get(run.strategyId);
    if (filter.name.trim() !== "" && (strategy === undefined || !named(strategy.name, filter.name))) return false;
    if (filter.timeframe !== "" && strategy?.timeframe !== filter.timeframe) return false;
    if (filter.group !== "" && (strategy?.group == null || folded(strategy.group) !== folded(filter.group))) return false;
    if (filter.status !== "" && strategy?.status !== filter.status) return false;
    if (filter.tag !== "" && !strategy?.tags.includes(filter.tag)) return false;
    if (filter.from !== "" && day(run.from) < filter.from) return false;
    if (filter.to !== "" && day(run.to) > filter.to) return false;
    return (
      reaches(run.headline?.trades, minTrades) &&
      reaches(run.headline?.annualReturnPct, minAnnual === null ? null : minAnnual / 100) &&
      reaches(run.headline?.sharpe, minSharpe)
    );
  });
}
