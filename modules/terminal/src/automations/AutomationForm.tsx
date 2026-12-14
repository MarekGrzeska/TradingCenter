import { useState } from "react";
import { Button } from "../ui/Button";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import {
  Refused,
  reasonsFor,
  type Automation,
  type AutomationIn,
  type AutomationsApi,
  type Catalog,
  type InputField,
} from "./automationsApi";

/**
 * One automation, created or replaced whole. The tools are only the catalogue's — what a run may be given at all — and a
 * refusal is shown beside the field it names, with anything about no field under the form.
 */

const DAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const FIELD = "rounded border border-border bg-panel px-2 py-1 text-sm text-ink";

function Reasons({ reasons }: { reasons: string[] }) {
  if (reasons.length === 0) return null;
  return (
    <ul className="text-xs text-critical" role="alert">
      {reasons.map((r) => (
        <li key={r}>{r}</li>
      ))}
    </ul>
  );
}

function defaultText(field: InputField): string {
  return field.default === null || field.default === undefined ? "" : String(field.default);
}

function parseDefault(type: InputField["type"], text: string): InputField["default"] {
  if (text.trim() === "") return null;
  if (type === "boolean") return text.trim() === "true";
  if (type === "number" || type === "integer") return Number(text);
  return text;
}

export function AutomationForm({
  api,
  catalog,
  existing,
  onSaved,
  onClose,
}: {
  api: AutomationsApi;
  catalog: Catalog;
  existing: Automation | null;
  onSaved(): void;
  onClose(): void;
}) {
  const [name, setName] = useState(existing?.name ?? "");
  const [skill, setSkill] = useState(existing?.skill ?? catalog.skills[0] ?? "");
  const [description, setDescription] = useState(existing?.description ?? "");
  const [inputs, setInputs] = useState<InputField[]>(existing?.inputs ?? []);
  const [tools, setTools] = useState<string[]>(existing?.tools ?? []);
  const [timeout, setTimeoutMinutes] = useState(existing?.timeout_minutes ?? 20);
  const [delay, setDelay] = useState(existing?.max_delay_minutes ?? 120);
  const [turns, setTurns] = useState(existing?.max_turns ?? 80);
  const [times, setTimes] = useState(existing?.schedule?.times.join(", ") ?? "");
  const [days, setDays] = useState<number[]>(existing?.schedule?.days ?? [1, 2, 3, 4, 5]);
  const [enabled, setEnabled] = useState(existing?.enabled ?? true);
  const [reasons, setReasons] = useState<string[]>([]);

  const surfaces = [...new Set(catalog.tools.map((t) => t.surface))];
  const named = ["name", "skill", "description", "inputs", "input", "tools", "timeout_minutes", "max_turns", "max_delay_minutes", "schedule"];
  const elsewhere = reasons.filter((r) => !named.some((f) => r.startsWith(`${f}:`) || r.startsWith(`${f}.`)));

  function setInput(index: number, change: Partial<InputField>) {
    setInputs((was) => was.map((field, i) => (i === index ? { ...field, ...change } : field)));
  }

  async function save() {
    setReasons([]);
    const timesList = times.split(/[,\s]+/).filter(Boolean);
    const body: AutomationIn = {
      skill,
      description,
      inputs,
      tools,
      timeout_minutes: timeout,
      max_turns: turns,
      max_delay_minutes: delay,
      schedule: timesList.length === 0 ? null : { times: timesList, days },
      enabled,
    };
    try {
      await api.save(name.trim(), body, new AbortController().signal);
      onSaved();
    } catch (cause) {
      if (cause instanceof Refused) setReasons(cause.reasons);
      throw cause;
    }
  }

  return (
    <ConfirmDialog
      title={existing ? `Edit ${existing.name}` : "New automation"}
      confirmLabel="Save"
      busyLabel="Saving…"
      size="wide"
      fallbackError="the automation could not be saved"
      onConfirm={save}
      onClose={onClose}
    >
      <div className="grid grid-cols-[10rem_1fr] items-start gap-x-3 gap-y-3 text-sm">
        <label htmlFor="automation-name" className="pt-1 text-ink-muted">Name</label>
        <div>
          <input id="automation-name" className={`${FIELD} w-64`} value={name} disabled={existing !== null}
            onChange={(e) => setName(e.target.value)} placeholder="psv-us100" />
          <Reasons reasons={reasonsFor(reasons, "name")} />
        </div>

        <label htmlFor="automation-skill" className="pt-1 text-ink-muted">Skill</label>
        <div>
          <select id="automation-skill" className={FIELD} value={skill} onChange={(e) => setSkill(e.target.value)}>
            {catalog.skills.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <Reasons reasons={reasonsFor(reasons, "skill")} />
        </div>

        <label htmlFor="automation-description" className="pt-1 text-ink-muted">Description</label>
        <textarea id="automation-description" className={`${FIELD} h-16`} value={description}
          onChange={(e) => setDescription(e.target.value)} />

        <span className="pt-1 text-ink-muted">Input</span>
        <div className="space-y-1">
          {inputs.map((field, index) => (
            <div key={index} className="flex flex-wrap items-center gap-2">
              <input aria-label="Field name" className={`${FIELD} w-32`} value={field.name}
                onChange={(e) => setInput(index, { name: e.target.value })} />
              <select aria-label="Field type" className={FIELD} value={field.type}
                onChange={(e) => setInput(index, { type: e.target.value as InputField["type"] })}>
                {["string", "number", "integer", "boolean"].map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
              <label className="flex items-center gap-1 text-xs text-ink-muted">
                <input type="checkbox" checked={field.required} onChange={(e) => setInput(index, { required: e.target.checked })} />
                required
              </label>
              <input aria-label="Field default" placeholder="default" className={`${FIELD} w-40`} value={defaultText(field)}
                onChange={(e) => setInput(index, { default: parseDefault(field.type, e.target.value) })} />
              <input aria-label="Field description" placeholder="what it is" className={`${FIELD} min-w-0 flex-1`}
                value={field.description} onChange={(e) => setInput(index, { description: e.target.value })} />
              <Button size="xs" tone="muted" onClick={() => setInputs((was) => was.filter((_, i) => i !== index))}>
                Remove
              </Button>
            </div>
          ))}
          <Button size="xs" onClick={() => setInputs((was) => [...was, { name: "", type: "string", description: "", required: false, default: null }])}>
            Add field
          </Button>
          <Reasons reasons={reasonsFor(reasons, "inputs")} />
        </div>

        <span className="pt-1 text-ink-muted">Tools</span>
        <div className="space-y-2">
          <Reasons reasons={reasonsFor(reasons, "tools")} />
          {surfaces.map((surface) => (
            <fieldset key={surface} className="rounded border border-border p-2">
              <legend className="px-1 text-xs text-ink-muted">{surface}</legend>
              <div className="flex flex-wrap gap-x-4 gap-y-1">
                {catalog.tools.filter((t) => t.surface === surface).map((t) => (
                  <label key={t.name} className="flex items-center gap-1 text-xs text-ink" title={t.description}>
                    <input
                      type="checkbox"
                      checked={tools.includes(t.name)}
                      onChange={(e) =>
                        setTools((was) => (e.target.checked ? [...was, t.name] : was.filter((x) => x !== t.name)))
                      }
                    />
                    {t.name.split("__").at(-1)}
                  </label>
                ))}
              </div>
            </fieldset>
          ))}
          {/* A tool saved earlier that the catalogue no longer offers: shown so the refusal it causes has a place. */}
          {tools.filter((t) => !catalog.tools.some((c) => c.name === t)).map((t) => (
            <label key={t} className="flex items-center gap-1 text-xs text-critical">
              <input type="checkbox" checked onChange={() => setTools((was) => was.filter((x) => x !== t))} />
              {t}
            </label>
          ))}
        </div>

        <label htmlFor="automation-timeout" className="pt-1 text-ink-muted">Time limit (min)</label>
        <div>
          <input id="automation-timeout" type="number" min={1} className={`${FIELD} w-24`} value={timeout}
            onChange={(e) => setTimeoutMinutes(Number(e.target.value))} />
          <Reasons reasons={reasonsFor(reasons, "timeout_minutes")} />
        </div>

        <label htmlFor="automation-turns" className="pt-1 text-ink-muted">Turn limit</label>
        <div>
          <input id="automation-turns" type="number" min={1} max={400} className={`${FIELD} w-24`} value={turns}
            onChange={(e) => setTurns(Number(e.target.value))} />
          <Reasons reasons={reasonsFor(reasons, "max_turns")} />
        </div>

        <label htmlFor="automation-delay" className="pt-1 text-ink-muted">Longest wait (min)</label>
        <div>
          <input id="automation-delay" type="number" min={1} className={`${FIELD} w-24`} value={delay}
            onChange={(e) => setDelay(Number(e.target.value))} />
          <Reasons reasons={reasonsFor(reasons, "max_delay_minutes")} />
        </div>

        <label htmlFor="automation-times" className="pt-1 text-ink-muted">Schedule (Warsaw)</label>
        <div className="space-y-1">
          <input id="automation-times" className={`${FIELD} w-64`} value={times} placeholder="06:30, 21:00 — empty: by hand"
            onChange={(e) => setTimes(e.target.value)} />
          <div className="flex gap-2">
            {DAY_LABELS.map((label, i) => (
              <label key={label} className="flex items-center gap-1 text-xs text-ink-muted">
                <input
                  type="checkbox"
                  checked={days.includes(i + 1)}
                  onChange={(e) =>
                    setDays((was) => (e.target.checked ? [...was, i + 1].sort() : was.filter((d) => d !== i + 1)))
                  }
                />
                {label}
              </label>
            ))}
          </div>
          <Reasons reasons={reasonsFor(reasons, "schedule")} />
        </div>

        <span className="text-ink-muted">Enabled</span>
        <label className="flex items-center gap-2 text-xs text-ink">
          <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />
          a disabled automation refuses every run, by hand or on schedule
        </label>
      </div>
      <Reasons reasons={elsewhere} />
    </ConfirmDialog>
  );
}
