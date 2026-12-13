import { Button } from "../ui/Button";
import type { ListView } from "./listView";
import {
  NO_STRATEGY_FILTER,
  ORIGIN_LABEL,
  ORIGINS,
  SECTION_LABEL,
  SECTION_ORDER_LABEL,
  STATUS_LABEL,
  STATUSES,
  STRATEGY_SORT_LABEL,
  type SectionKey,
  type SectionOrder,
  type StrategyFilter,
  type StrategySortKey,
} from "./order";
import { interval } from "./present";
import type { Origin, StrategyStatus } from "./strategiesApi";

const field = "rounded border border-border bg-panel px-2 py-1 text-ink";

/** How the list is split, sorted and narrowed. Every choice lands in `ListView`, which the browser keeps. */
export function StrategyListBar({
  view,
  onChange,
  groups,
  tags,
  symbols,
  timeframes,
  hiddenRejected,
  narrow,
}: {
  view: ListView;
  onChange(change: Partial<ListView>): void;
  groups: readonly string[];
  tags: readonly string[];
  symbols: readonly string[];
  timeframes: readonly string[];
  hiddenRejected: number;
  narrow: boolean;
}) {
  const filter = view.filter;
  const narrowBy = (change: Partial<StrategyFilter>) => onChange({ filter: { ...filter, ...change } });
  // A saved value no longer among the options (a group nobody carries now) is still offered: it still narrows the list.
  const choose = <T extends string>(label: string, value: T, options: readonly T[], said: (value: T) => string, set: (value: T) => void, any?: string) => (
    <select aria-label={label} value={value} onChange={(e) => set(e.target.value as T)} className={field}>
      {any !== undefined && <option value="">{any}</option>}
      {(value === "" || options.includes(value) ? options : [value, ...options]).map((option) => (
        <option key={option} value={option}>
          {said(option)}
        </option>
      ))}
    </select>
  );
  const filtered = Object.entries(filter).some(([key, value]) => key !== "showRejected" && value !== "");

  return (
    <div role="search" aria-label="Układ i filtry strategii" className={`flex flex-col gap-2 text-xs ${narrow ? "" : "sm:flex-row sm:flex-wrap sm:items-center"}`}>
      <div className="flex flex-wrap items-center gap-2">
        <input
          type="search"
          value={filter.query}
          onChange={(e) => narrowBy({ query: e.target.value })}
          placeholder="szukaj w nazwach"
          aria-label="szukaj strategii"
          className={`${field} ${narrow ? "w-full" : "w-60"} placeholder:text-ink-faint`}
        />
        <label className="flex items-center gap-1 text-ink-muted">
          podział
          {choose<SectionKey>("Podział na sekcje", view.by, Object.keys(SECTION_LABEL) as SectionKey[], (k) => SECTION_LABEL[k], (by) => onChange({ by }))}
        </label>
        <label className="flex items-center gap-1 text-ink-muted">
          sortuj
          {choose<StrategySortKey>(
            "Sortowanie strategii",
            view.sort.key,
            Object.keys(STRATEGY_SORT_LABEL) as StrategySortKey[],
            (k) => STRATEGY_SORT_LABEL[k],
            (key) => onChange({ sort: { ...view.sort, key } }),
          )}
        </label>
        <Button
          size="2xs"
          tone="muted"
          aria-label={view.sort.descending ? "malejąco" : "rosnąco"}
          title={view.sort.descending ? "malejąco — kliknij, by odwrócić" : "rosnąco — kliknij, by odwrócić"}
          onClick={() => onChange({ sort: { ...view.sort, descending: !view.sort.descending } })}
        >
          {view.sort.descending ? "↓" : "↑"}
        </Button>
        {view.by !== "none" &&
          choose<SectionOrder>(
            "Kolejność sekcji",
            view.sectionOrder,
            Object.keys(SECTION_ORDER_LABEL) as SectionOrder[],
            (k) => `sekcje ${SECTION_ORDER_LABEL[k]}`,
            (sectionOrder) => onChange({ sectionOrder }),
          )}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {choose<StrategyStatus | "">("Filtr stanu", filter.status, STATUSES, (s) => STATUS_LABEL[s as StrategyStatus], (status) => narrowBy({ status }), "każdy stan")}
        {(groups.length > 0 || filter.group !== "") && choose("Filtr grupy", filter.group, groups, (g) => g, (group) => narrowBy({ group }), "każda grupa")}
        {(tags.length > 0 || filter.tag !== "") && choose("Filtr tagu", filter.tag, tags, (t) => t, (tag) => narrowBy({ tag }), "każdy tag")}
        {choose<Origin | "">("Filtr pochodzenia", filter.origin, ORIGINS, (o) => ORIGIN_LABEL[o as Origin], (origin) => narrowBy({ origin }), "każde pochodzenie")}
        {(symbols.length > 1 || filter.symbol !== "") && choose("Filtr instrumentu", filter.symbol, symbols, (s) => s, (symbol) => narrowBy({ symbol }), "każdy instrument")}
        {choose("Interwał strategii", filter.timeframe, timeframes, interval, (timeframe) => narrowBy({ timeframe }), "każdy interwał")}
        {(hiddenRejected > 0 || filter.showRejected) && filter.status !== "rejected" && (
          <label className="flex items-center gap-1 text-ink-muted">
            <input type="checkbox" checked={filter.showRejected} onChange={(e) => narrowBy({ showRejected: e.target.checked })} />
            {filter.showRejected ? "pokaż odrzucone" : `pokaż odrzucone (ukryte: ${hiddenRejected})`}
          </label>
        )}
        {filtered && (
          <Button size="2xs" tone="muted" onClick={() => onChange({ filter: { ...NO_STRATEGY_FILTER, showRejected: filter.showRejected } })}>
            Wyczyść filtry
          </Button>
        )}
      </div>
    </div>
  );
}
