import { useEffect, useState } from "react";
import { safeLocalStorage } from "../data/storage";
import {
  NO_STRATEGY_FILTER,
  ORIGINS,
  SECTION_LABEL,
  SECTION_ORDER_LABEL,
  STATUSES,
  STRATEGY_SORT_LABEL,
  type SectionKey,
  type SectionOrder,
  type StrategyFilter,
  type StrategySort,
} from "./order";

/** How the operator laid the strategy list out — kept in this browser between visits, not on the server. */
export interface ListView {
  by: SectionKey;
  sort: StrategySort;
  sectionOrder: SectionOrder;
  filter: StrategyFilter;
  /** `by:key` of every collapsed section, so collapsing under one split says nothing about another. */
  collapsed: string[];
}

export const DEFAULT_LIST_VIEW: ListView = {
  by: "group",
  sort: { key: "changed", descending: true },
  sectionOrder: "name",
  filter: NO_STRATEGY_FILTER,
  collapsed: [],
};

export const LIST_VIEW_KEY = "tc.strategies.listView";

/** The saved value when it is one of `known`, else the default: a key a later version renamed must not break the tab. */
function oneOf<T>(value: unknown, known: readonly T[], fallback: T): T {
  return known.includes(value as T) ? (value as T) : fallback;
}

const text = (value: unknown) => (typeof value === "string" ? value : "");

/** What was saved, field by field over the defaults: a field a later version added is there even in a layout saved
 *  before it, and a value nobody knows any more is the default. */
export function readListView(saved: string | null): ListView {
  if (saved === null) return DEFAULT_LIST_VIEW;
  let parsed: Record<string, unknown>;
  try {
    const value: unknown = JSON.parse(saved);
    if (typeof value !== "object" || value === null) return DEFAULT_LIST_VIEW;
    parsed = value as Record<string, unknown>;
  } catch {
    return DEFAULT_LIST_VIEW;
  }
  const sort = (parsed.sort ?? {}) as Record<string, unknown>;
  const filter = (parsed.filter ?? {}) as Record<string, unknown>;
  const base = DEFAULT_LIST_VIEW;
  return {
    by: oneOf(parsed.by, Object.keys(SECTION_LABEL) as SectionKey[], base.by),
    sort: {
      key: oneOf(sort.key, Object.keys(STRATEGY_SORT_LABEL) as StrategySort["key"][], base.sort.key),
      descending: typeof sort.descending === "boolean" ? sort.descending : base.sort.descending,
    },
    sectionOrder: oneOf(parsed.sectionOrder, Object.keys(SECTION_ORDER_LABEL) as SectionOrder[], base.sectionOrder),
    filter: {
      query: text(filter.query),
      status: oneOf(filter.status, ["", ...STATUSES] as StrategyFilter["status"][], ""),
      tag: text(filter.tag),
      origin: oneOf(filter.origin, ["", ...ORIGINS] as StrategyFilter["origin"][], ""),
      group: text(filter.group),
      symbol: text(filter.symbol),
      timeframe: text(filter.timeframe),
      showRejected: filter.showRejected === true,
    },
    collapsed: Array.isArray(parsed.collapsed) ? parsed.collapsed.filter((k): k is string => typeof k === "string") : [],
  };
}

export function useListView(): [ListView, (change: Partial<ListView>) => void] {
  const [view, setView] = useState(() => readListView(safeLocalStorage()?.getItem(LIST_VIEW_KEY) ?? null));
  useEffect(() => {
    try {
      safeLocalStorage()?.setItem(LIST_VIEW_KEY, JSON.stringify(view));
    } catch {
      // A full or blocked storage costs the layout at the next visit, nothing else.
    }
  }, [view]);
  return [view, (change) => setView((current) => ({ ...current, ...change }))];
}

export const collapseKey = (by: SectionKey, section: string) => `${by}:${section}`;
