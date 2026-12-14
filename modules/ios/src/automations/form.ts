// The run form: what the operator typed into an automation's input fields, as the input the package takes, or every field
// that stops it from being sent. The package checks the same again; this only keeps a run nobody could start from Face ID.
import type { components as Automations } from "../data/contract.automations.generated.ts";

type Field = Automations["schemas"]["InputFieldIO"];
export type InputValue = string | number | boolean;

export type Prepared = { ok: true; input: Record<string, InputValue> } | { ok: false; problems: Record<string, string> };

/** What a field shows before anything is typed: its default, as text. */
export const initialText = (field: Field): string => (field.default === null || field.default === undefined ? "" : String(field.default));

function value(field: Field, text: string): InputValue | string {
  const type = field.type ?? "string";
  if (type === "boolean") return text === "true";
  if (type === "string") return text;
  const parsed = Number(text.replace(",", "."));
  if (!Number.isFinite(parsed)) return "to nie jest liczba";
  if (type === "integer" && !Number.isInteger(parsed)) return "to musi być liczba całkowita";
  return parsed;
}

/** An empty field that is not required is left out, so the package fills its default. */
export function prepareInput(fields: readonly Field[], texts: Record<string, string>): Prepared {
  const input: Record<string, InputValue> = {};
  const problems: Record<string, string> = {};
  for (const field of fields) {
    const text = (texts[field.name] ?? initialText(field)).trim();
    if (text === "" && field.type !== "boolean") {
      if (field.required && (field.default === null || field.default === undefined)) problems[field.name] = "pole wymagane";
      continue;
    }
    const parsed = value(field, text);
    if (typeof parsed === "string" && field.type !== "string" && field.type !== undefined) problems[field.name] = parsed;
    else input[field.name] = parsed;
  }
  return Object.keys(problems).length ? { ok: false, problems } : { ok: true, input };
}

const STATUS: Record<string, string> = {
  queued: "w kolejce",
  running: "trwa",
  completed: "zakończony",
  failed: "nieudany",
  cancelled: "anulowany",
  expired: "przeterminowany",
};
const SOURCE: Record<string, string> = { operator: "ręcznie", schedule: "harmonogram", alert: "reguła alertu" };

export const statusText = (status: string): string => STATUS[status] ?? status;
export const sourceText = (source: string): string => SOURCE[source] ?? source;

const DAYS = ["pn", "wt", "śr", "cz", "pt", "sb", "nd"];

/** "07:30 · pn–pt", "07:30, 15:00 · codziennie", or "bez harmonogramu". */
export function scheduleText(schedule: Automations["schemas"]["ScheduleIO"] | null): string {
  if (schedule === null || schedule.times.length === 0) return "bez harmonogramu";
  const days = [...(schedule.days ?? [1, 2, 3, 4, 5, 6, 7])].sort((a, b) => a - b);
  const every = days.length === 7;
  const weekdays = days.join(",") === "1,2,3,4,5";
  const which = every ? "codziennie" : weekdays ? "pn–pt" : days.map((d) => DAYS[d - 1] ?? String(d)).join(", ");
  return `${schedule.times.join(", ")} · ${which}`;
}

/** "1 pytanie", "3 pytania", "5 pytań" — or nothing when no question waits. */
export function questionsBadge(n: number): string | null {
  if (n <= 0) return null;
  const word = n === 1 ? "pytanie" : [2, 3, 4].includes(n % 10) && ![12, 13, 14].includes(n % 100) ? "pytania" : "pytań";
  return `${n} ${word}`;
}
