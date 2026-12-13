import { useState } from "react";
import { Button } from "../ui/Button";
import { ORIGIN_LABEL, STATUS_LABEL, STATUSES } from "./order";
import type { LabelChange, StrategyItem, StrategyStatus } from "./strategiesApi";

/** The `<datalist>` both group fields suggest from: every group in use, so one subject keeps one name. */
export const GROUPS_LIST_ID = "strategy-groups-in-use";

const field = "rounded border border-border bg-panel px-2 py-1 text-xs text-ink placeholder:text-ink-faint";

/** Applies a change and answers the strategies as written, or null when refused — the caller shows why. */
type Apply = (change: LabelChange) => Promise<StrategyItem[] | null>;

/** The open strategy's labels beside its editor. A label is not the document: nothing here marks the editor changed. */
export function LabelsPanel({ item, onApply }: { item: StrategyItem; onApply: Apply }) {
  const [group, setGroup] = useState(item.group ?? "");
  const [tag, setTag] = useState("");
  const [busy, setBusy] = useState(false);
  const groupChanged = group.trim() !== (item.group ?? "");

  async function apply(change: LabelChange, after?: () => void) {
    setBusy(true);
    try {
      const written = await onApply(change);
      if (written === null) return;
      // The spelling the package kept, which may not be the one typed: `fomc` joins `FOMC`.
      setGroup(written.find((s) => s.id === item.id)?.group ?? "");
      after?.();
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-label="Etykiety strategii" className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded border border-border bg-panel px-3 py-2 text-xs text-ink-muted">
      <form
        className="flex items-center gap-1"
        onSubmit={(e) => {
          e.preventDefault();
          if (groupChanged) void apply({ group: group.trim() });
        }}
      >
        <label className="flex items-center gap-1">
          grupa
          <input aria-label="Grupa" list={GROUPS_LIST_ID} value={group} onChange={(e) => setGroup(e.target.value)} placeholder="bez grupy" className={`${field} w-44`} />
        </label>
        {groupChanged && (
          <Button size="2xs" type="submit" disabled={busy}>
            Ustaw grupę
          </Button>
        )}
      </form>
      <label className="flex items-center gap-1">
        stan
        <select
          aria-label="Stan"
          value={item.status}
          disabled={busy}
          onChange={(e) => void apply({ status: e.target.value as StrategyStatus })}
          className={field}
        >
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {STATUS_LABEL[s]}
            </option>
          ))}
        </select>
      </label>
      <span className="flex flex-wrap items-center gap-1">
        tagi
        {item.tags.map((t) => (
          <span key={t} className="flex items-center gap-0.5 rounded border border-border px-1 text-ink-secondary">
            #{t}
            <button type="button" aria-label={`zdejmij tag ${t}`} disabled={busy} className="text-ink-faint hover:text-critical" onClick={() => void apply({ removeTags: [t] })}>
              ×
            </button>
          </span>
        ))}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (tag.trim() !== "") void apply({ addTags: [tag] }, () => setTag(""));
          }}
        >
          <input aria-label="Nowy tag" value={tag} onChange={(e) => setTag(e.target.value)} placeholder="+ tag" className={`${field} w-24`} />
        </form>
      </span>
      <span className="ml-auto text-ink-faint">
        pochodzenie: {ORIGIN_LABEL[item.origin]}
        {item.origin === "automation" && ` ${item.originAutomation ?? ""}, bieg ${item.originRunId ?? ""}`}
      </span>
    </section>
  );
}

/** One action over every selected strategy: a group, a status, a tag added or taken away — all of them or none. */
export function BulkLabels({ count, onApply, onClear }: { count: number; onApply: Apply; onClear(): void }) {
  const [group, setGroup] = useState("");
  const [tag, setTag] = useState("");
  const [busy, setBusy] = useState(false);

  async function apply(change: LabelChange) {
    setBusy(true);
    try {
      await onApply(change);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div role="toolbar" aria-label="Etykiety zaznaczonych" className="flex flex-wrap items-center gap-2 rounded border border-primary-line bg-primary-soft px-3 py-1.5 text-xs text-ink">
      <span className="font-medium">Zaznaczone: {count}</span>
      <form
        className="flex items-center gap-1"
        onSubmit={(e) => {
          e.preventDefault();
          void apply({ group: group.trim() });
        }}
      >
        <input aria-label="Grupa zaznaczonych" list={GROUPS_LIST_ID} value={group} onChange={(e) => setGroup(e.target.value)} placeholder="grupa (pusta zdejmuje)" className={`${field} w-48`} />
        <Button size="2xs" type="submit" disabled={busy}>
          Ustaw grupę
        </Button>
      </form>
      <select
        aria-label="Stan zaznaczonych"
        value=""
        disabled={busy}
        onChange={(e) => e.target.value !== "" && void apply({ status: e.target.value as StrategyStatus })}
        className={field}
      >
        <option value="">ustaw stan…</option>
        {STATUSES.map((s) => (
          <option key={s} value={s}>
            {STATUS_LABEL[s]}
          </option>
        ))}
      </select>
      <input aria-label="Tag zaznaczonych" value={tag} onChange={(e) => setTag(e.target.value)} placeholder="tag" className={`${field} w-28`} />
      <Button size="2xs" disabled={busy || tag.trim() === ""} onClick={() => void apply({ addTags: [tag] })}>
        Dodaj tag
      </Button>
      <Button size="2xs" tone="muted" disabled={busy || tag.trim() === ""} onClick={() => void apply({ removeTags: [tag] })}>
        Zdejmij tag
      </Button>
      <Button size="2xs" tone="muted" onClick={onClear}>
        Odznacz
      </Button>
    </div>
  );
}
