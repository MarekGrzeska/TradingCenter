import { formatInstant } from "../ui/formatTime";
import { STATUS_LABEL, trials, type StrategySection } from "./order";
import { interval } from "./present";
import type { StrategyItem, StrategyStatus } from "./strategiesApi";

const changed = (d: Date) => formatInstant(d.getTime() / 1000).slice(0, 16);
const percent = (value: number) => `${value >= 0 ? "+" : ""}${(value * 100).toFixed(1)}%`;

const STATUS_TONE: Record<StrategyStatus, string> = {
  new: "bg-panel-strong text-ink-muted",
  research: "bg-secondary-soft text-secondary-strong",
  watch: "bg-warning-soft text-warning",
  candidate: "bg-primary-soft text-primary",
  demo: "bg-primary-soft text-primary",
  live: "bg-primary-strong text-ink-inverse",
  rejected: "bg-panel-strong text-ink-faint line-through",
};

function Card({ item, shortName, open, wide, selected, onOpen, onSelect }: {
  item: StrategyItem;
  shortName: string;
  open: boolean;
  wide: boolean;
  selected: boolean;
  onOpen(): void;
  onSelect(on: boolean): void;
}) {
  const annual = item.latestRun?.annualReturnPct ?? null;
  return (
    <li className={`relative ${selected ? "rounded ring-1 ring-primary-line" : ""}`}>
      <input
        type="checkbox"
        aria-label={`zaznacz ${item.name}`}
        checked={selected}
        onChange={(e) => onSelect(e.target.checked)}
        className={wide ? "absolute top-3 right-3" : "absolute top-2 left-1"}
      />
      <button
        type="button"
        title={item.name}
        onClick={onOpen}
        className={
          wide
            ? "flex h-full w-full flex-col gap-2 rounded border border-border bg-panel p-3 pr-8 text-left transition-colors hover:border-primary-line hover:bg-panel-strong"
            : `w-full rounded border-l-2 py-1.5 pr-2 pl-6 text-left ${open ? "border-primary bg-panel-strong" : "border-transparent hover:bg-panel"}`
        }
      >
        <span className={`block text-ink ${wide ? "text-sm font-medium" : "line-clamp-2 text-xs font-medium"}`}>{shortName}</span>
        <span className="flex flex-wrap items-center gap-1 text-[10px]">
          <span className={`rounded px-1.5 py-px font-medium ${STATUS_TONE[item.status]}`}>{STATUS_LABEL[item.status]}</span>
          {item.tags.map((tag) => (
            <span key={tag} className="rounded border border-border px-1 py-px text-ink-muted">
              #{tag}
            </span>
          ))}
          {item.origin === "automation" && (
            <span className="text-ink-faint" title={`bieg ${item.originRunId ?? ""}`}>
              z automatyzacji {item.originAutomation}
            </span>
          )}
        </span>
        <span className="mt-auto flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-ink-muted">
          <span className="rounded bg-secondary-soft px-1.5 py-px font-medium text-secondary-strong">
            {item.symbol} · {interval(item.timeframe)}
          </span>
          <span>rew. {item.latestRevision}</span>
          <span className={item.latestAuthor === "agent" ? "text-ink-muted" : "text-primary"}>
            {item.latestAuthor === "agent" ? "agent" : "operator"}
          </span>
          <span className={item.trials === 0 ? "text-ink-faint" : "text-ink-secondary"}>{trials(item.trials)}</span>
          {annual !== null && (
            <span className={annual >= 0 ? "text-primary tabular-nums" : "text-critical tabular-nums"} title="zwrot roczny ostatniego uruchomienia">
              {percent(annual)}/r
            </span>
          )}
          {wide && <span className="ml-auto text-ink-faint tabular-nums">{changed(item.changedAt)}</span>}
        </span>
      </button>
    </li>
  );
}

/** The strategies in the sections the operator chose: a grid of cards over the whole tab while none is open, a narrow
 *  column beside the editor once one is. A section collapses; split by nothing, there is one section and no header. */
export function StrategyList({
  sections,
  collapsed,
  onCollapse,
  selected,
  onSelect,
  openId,
  wide,
  onOpen,
}: {
  sections: readonly StrategySection[];
  collapsed: ReadonlySet<string>;
  onCollapse(section: string, collapse: boolean): void;
  selected: ReadonlySet<number>;
  onSelect(id: number, on: boolean): void;
  openId: number | null;
  wide: boolean;
  onOpen(id: number): void;
}) {
  const headless = sections.length === 1 && sections[0].key === "";
  return (
    <div className={wide ? "space-y-5" : "space-y-3"}>
      {sections.map((section) => {
        const shut = collapsed.has(section.key);
        return (
          <section key={section.key} aria-label={headless ? "Strategie" : section.label}>
            {!headless && (
              <h2 className="mb-1.5 border-b border-border pb-1">
                <button
                  type="button"
                  aria-expanded={!shut}
                  onClick={() => onCollapse(section.key, !shut)}
                  className={`flex items-baseline gap-2 text-xs font-semibold tracking-wide text-secondary-strong ${section.empty ? "italic" : "uppercase"}`}
                >
                  <span aria-hidden>{shut ? "▸" : "▾"}</span>
                  {section.label}
                  <span className="font-normal text-ink-faint normal-case">{section.strategies.length}</span>
                </button>
              </h2>
            )}
            {!shut && (
              <ul className={wide ? "grid grid-cols-[repeat(auto-fill,minmax(18rem,1fr))] gap-2" : "space-y-0.5"}>
                {section.strategies.map(({ item, shortName }) => (
                  <Card
                    key={item.id}
                    item={item}
                    shortName={shortName}
                    open={item.id === openId}
                    wide={wide}
                    selected={selected.has(item.id)}
                    onOpen={() => onOpen(item.id)}
                    onSelect={(on) => onSelect(item.id, on)}
                  />
                ))}
              </ul>
            )}
          </section>
        );
      })}
    </div>
  );
}
