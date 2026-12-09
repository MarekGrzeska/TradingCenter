// The rule form on the phone, on the wire types of the generated contract (design D3 of ios-alert-rules: the terminal's form
// is its own code over its own mappers). Everything a form may offer comes from the catalogue; what is typed is a name, a
// number, a template and a filter value the catalogue has not seen. The package refuses the rest, at the field.
import type { AlarmState } from "../alarm/alarm.ts";
import type { components } from "../data/contract.alerts.generated.ts";

type Schemas = components["schemas"];
export type Catalog = Schemas["CatalogOut"];
export type Rule = Schemas["RuleOut"];
export type RuleIn = Schemas["RuleIn"];
export type Tool = Schemas["ToolOut"];
export type EventType = Schemas["EventTypeOut"];
export type Defect = Schemas["Defect"];
export type Comparison = Schemas["ConditionSource"]["comparison"];
export type FilterOp = Schemas["FilterTerm"]["op"];
export type Mode = RuleIn["mode"];

export const COMPARISON_LABEL: Record<Comparison, string> = { gt: "powyżej", gte: "co najmniej", lt: "poniżej", lte: "co najwyżej", eq: "równa się" };
export const OP_LABEL: Record<FilterOp, string> = {
  eq: "jest",
  ne: "nie jest",
  in: "jest jednym z",
  gt: "większe niż",
  gte: "co najmniej",
  lt: "mniejsze niż",
  lte: "co najwyżej",
  contains: "zawiera",
};

interface PropertySchema {
  type?: string | string[];
  anyOf?: { type?: string }[];
  enum?: unknown[];
  description?: string;
}

type Kind = "string" | "number" | "boolean" | "array";

function declaredType(schema: PropertySchema | undefined): string | undefined {
  if (!schema) return undefined;
  const declared = Array.isArray(schema.type) ? schema.type.find((one) => one !== "null") : schema.type;
  return declared ?? schema.anyOf?.map((one) => one.type).find((one) => one !== undefined && one !== "null");
}

/** The one type an attribute has once `null` is set aside, in the four a filter knows. */
export function attributeKind(schema: PropertySchema | undefined): Kind | null {
  const named = declaredType(schema);
  if (named === "string") return "string";
  if (named === "number" || named === "integer") return "number";
  if (named === "boolean") return "boolean";
  if (named === "array") return "array";
  return null;
}

// The same table the package refuses by (alerts/validation.py, OPS_BY_TYPE).
const OPS: Record<Kind, FilterOp[]> = {
  string: ["eq", "ne", "in", "contains"],
  number: ["eq", "ne", "gt", "gte", "lt", "lte", "in"],
  boolean: ["eq", "ne"],
  array: ["contains"],
};

export const opsFor = (kind: Kind | null): FilterOp[] => (kind === null ? [] : OPS[kind]);

export function attributesOf(type: EventType | undefined): Record<string, PropertySchema> {
  return ((type?.schema as { properties?: Record<string, PropertySchema> } | undefined)?.properties ?? {}) as Record<string, PropertySchema>;
}

/** The attributes a filter can compare. */
export const filterableAttributes = (type: EventType | undefined): string[] =>
  Object.entries(attributesOf(type))
    .filter(([, schema]) => opsFor(attributeKind(schema)).length > 0)
    .map(([name]) => name);

/** The tools a value rule can watch: those whose answer has a number to compare. */
export const watchableTools = (catalog: Catalog): Tool[] => catalog.tools.filter((tool) => tool.number_fields.length > 0);

/** The strategies package's live formula: written by the agent, shown verbatim, never typed on the phone. */
export const FORMULA_TOOL = "formula_value";
/** The agent package's distance from a drawing: the id comes from the chart's drawings, which the agent reads. */
export const DRAWING_TOOL = "drawing_distance";
const AGENT_TOOLS: readonly string[] = [FORMULA_TOOL, DRAWING_TOOL];

/** The tools a sheet may choose: the agent's only for the rule that already has one. */
export const offeredTools = (catalog: Catalog, form: Pick<RuleForm, "tool">): Tool[] =>
  watchableTools(catalog).filter((tool) => !AGENT_TOOLS.includes(tool.name) || form.tool === tool.name);

export const isAgentTool = (name: string): boolean => AGENT_TOOLS.includes(name);

export interface Formula {
  symbol: string;
  resolution: string;
  text: string;
}

export function formulaOf(source: Rule["source"]): Formula | null {
  if (source.kind !== "condition" || source.tool_name !== FORMULA_TOOL) return null;
  const given = source.arguments ?? {};
  return { symbol: String(given.symbol ?? ""), resolution: String(given.resolution ?? ""), text: String(given.formula ?? "") };
}

export const COMPARISON_SIGN: Record<Comparison, string> = { gt: ">", gte: "≥", lt: "<", lte: "≤", eq: "=" };

type Authored = Pick<Rule, "created_by" | "created_at" | "updated_by" | "updated_at">;

/** "od agenta" when the agent made the rule or wrote it last, with which write was its; `null` for the operator's own. */
export function authorBadge(rule: Authored, when: (iso: string) => string): { label: string; detail: string } | null {
  if (rule.created_by !== "agent" && rule.updated_by !== "agent") return null;
  const who = (author: Rule["created_by"]) => (author === "agent" ? "agent" : "operator");
  const changed = rule.updated_at === rule.created_at ? "" : ` · ostatnio zmienił ${who(rule.updated_by)} ${when(rule.updated_at)}`;
  return { label: "od agenta", detail: `Założył ${who(rule.created_by)} ${when(rule.created_at)}${changed}` };
}

export function ageText(seconds: number): string {
  if (seconds < 60) return `${Math.max(0, Math.round(seconds))} s temu`;
  if (seconds < 3600) return `${Math.round(seconds / 60)} min temu`;
  if (seconds < 86_400) return `${Math.round(seconds / 3600)} h temu`;
  return `${Math.round(seconds / 86_400)} d temu`;
}

/** A value rule's last reading and its age; older than ten of its intervals it says it is not current. */
export function lastValueOf(rule: Pick<Rule, "source" | "last_value" | "last_value_at">, now: Date): { text: string; stale: boolean } | null {
  if (rule.source.kind !== "condition" || rule.last_value == null || rule.last_value_at == null) return null;
  const age = (now.getTime() - new Date(rule.last_value_at).getTime()) / 1000;
  const stale = age > rule.source.poll_interval_seconds * 10;
  const value = rule.last_value.toLocaleString("pl-PL", { maximumFractionDigits: 4 });
  return { text: `ostatnia wartość ${value} · ${ageText(age)}${stale ? " — nie jest bieżąca" : ""}`, stale };
}

export interface ArgumentField {
  name: string;
  required: boolean;
  description: string;
  kind: "symbol" | "choice" | "number" | "text";
  choices: string[];
}

/** The fields a tool's arguments make: an instrument among those the archive follows, an enumeration among its values. */
export function argumentFields(tool: Tool | undefined, symbols: string[]): ArgumentField[] {
  if (!tool) return [];
  const schema = tool.arguments as { properties?: Record<string, PropertySchema>; required?: string[] };
  const required = new Set(schema.required ?? []);
  return Object.entries(schema.properties ?? {}).map(([name, prop]) => {
    const choices = Array.isArray(prop.enum) ? prop.enum.map(String) : [];
    const type = declaredType(prop);
    const kind: ArgumentField["kind"] =
      name === "symbol" && symbols.length > 0 ? "symbol" : choices.length > 0 ? "choice" : type === "integer" || type === "number" ? "number" : "text";
    return { name, required: required.has(name), description: prop.description ?? "", kind, choices: kind === "symbol" ? symbols : choices };
  });
}

export interface TermForm {
  attribute: string;
  op: FilterOp;
  /** As typed or chosen; `in` takes values separated by commas. */
  value: string;
}

export interface RuleForm {
  name: string;
  kind: "condition" | "event";
  tool: string;
  args: Record<string, string>;
  fieldPath: string;
  comparison: Comparison;
  threshold: string;
  interval: string;
  eventType: string;
  terms: TermForm[];
  /** Empty: no Telegram. */
  destination: string;
  bot: string;
  push: boolean;
  /** Rings the phone like an alarm clock; only with `push`. */
  alarm: boolean;
  template: string;
  cooldown: string;
  mode: Mode;
  maxPerHour: string;
  enabled: boolean;
  /** Set in the terminal and carried untouched here: a rule saved from the phone keeps the automation it starts. */
  automation: string | null;
  automationInput: Record<string, string>;
}

export const recipientNames = (catalog: Catalog): string[] => [...new Set(catalog.destinations.map((one) => one.name))];

/** The bots a recipient is reached through, receiving ones first. */
export function botsOf(destination: string, catalog: Catalog): { name: string; receives: boolean }[] {
  return catalog.destinations
    .filter((one) => one.name === destination)
    .map((one) => ({ name: one.bot, receives: one.receives }))
    .sort((a, b) => Number(b.receives) - Number(a.receives));
}

/** A new rule from the phone tells the phone, and Telegram only when it is asked to (spec ios-alerts). */
export function blankForm(catalog: Catalog): RuleForm {
  const tool = offeredTools(catalog, { tool: "" })[0];
  return {
    name: "",
    kind: tool !== undefined || catalog.event_types.length === 0 ? "condition" : "event",
    tool: tool?.name ?? "",
    args: {},
    fieldPath: tool?.number_fields[0] ?? "",
    comparison: "gt",
    threshold: "",
    interval: String(Math.max(catalog.min_interval_seconds, 60)),
    eventType: catalog.event_types[0]?.name ?? "",
    terms: [],
    destination: "",
    bot: "",
    push: true,
    alarm: false,
    template: "",
    cooldown: "",
    mode: "repeat",
    maxPerHour: "",
    enabled: true,
    automation: null,
    automationInput: {},
  };
}

/** The form a rule (stored, or proposed by a draft) fills. */
export function formFrom(rule: RuleIn | Rule, catalog: Catalog): RuleForm {
  const blank = blankForm(catalog);
  const destination = rule.destination ?? "";
  const bots = botsOf(destination, catalog);
  const common = {
    name: rule.name,
    destination,
    // A rule written before a recipient could have several bots has none: the form shows the one it means.
    bot: rule.bot ?? (bots.length === 1 ? (bots[0]?.name ?? "") : ""),
    push: rule.push_enabled ?? false,
    alarm: rule.alarm ?? false,
    template: rule.template ?? "",
    cooldown: rule.cooldown_seconds == null ? "" : String(rule.cooldown_seconds),
    mode: rule.mode,
    maxPerHour: rule.max_per_hour == null ? "" : String(rule.max_per_hour),
    enabled: rule.enabled,
    automation: rule.automation ?? null,
    automationInput: rule.automation_input ?? {},
  };
  const source = rule.source;
  if (source.kind === "condition") {
    return {
      ...blank,
      ...common,
      kind: "condition",
      tool: source.tool_name,
      args: Object.fromEntries(Object.entries(source.arguments ?? {}).map(([name, value]) => [name, String(value)])),
      fieldPath: source.field_path,
      comparison: source.comparison,
      threshold: source.threshold,
      interval: String(source.poll_interval_seconds),
    };
  }
  return {
    ...blank,
    ...common,
    kind: "event",
    eventType: source.event_type,
    terms: (source.filter ?? []).map((term) => ({ attribute: term.attribute, op: term.op, value: Array.isArray(term.value) ? term.value.join(", ") : String(term.value) })),
  };
}

function numberOrNull(text: string): number | null {
  const trimmed = text.trim().replace(",", ".");
  if (trimmed === "") return null;
  const parsed = Number(trimmed);
  return Number.isFinite(parsed) ? parsed : null;
}

function termValue(term: TermForm, type: EventType | undefined): Schemas["FilterTerm"]["value"] {
  const kind = attributeKind(attributesOf(type)[term.attribute]);
  if (term.op === "in") return [...new Set(term.value.split(",").map((one) => one.trim()).filter(Boolean))];
  if (kind === "number") return numberOrNull(term.value) ?? term.value;
  if (kind === "boolean") return term.value !== "false";
  return term.value;
}

/** The rule the form describes. A number that is not one goes as typed, so the package names it at its field. */
export function inputFrom(form: RuleForm, catalog: Catalog): RuleIn {
  const telegram = form.destination !== "";
  const common = {
    name: form.name.trim(),
    destination: telegram ? form.destination : null,
    bot: telegram && form.bot !== "" ? form.bot : null,
    push_enabled: form.push,
    alarm: form.push && form.alarm,
    template: form.template,
    cooldown_seconds: numberOrNull(form.cooldown),
    mode: form.mode,
    max_per_hour: numberOrNull(form.maxPerHour),
    enabled: form.enabled,
    automation: form.automation,
    automation_input: form.automationInput,
  };
  if (form.kind === "condition") {
    const tool = catalog.tools.find((one) => one.name === form.tool);
    const args: Record<string, unknown> = {};
    for (const field of argumentFields(tool, catalog.symbols)) {
      const typed = form.args[field.name]?.trim() ?? "";
      if (typed !== "") args[field.name] = field.kind === "number" ? (numberOrNull(typed) ?? typed) : typed;
    }
    return {
      ...common,
      source: {
        kind: "condition",
        tool_name: form.tool,
        arguments: args,
        field_path: form.fieldPath,
        comparison: form.comparison,
        threshold: form.threshold.trim().replace(",", "."),
        poll_interval_seconds: numberOrNull(form.interval) ?? 0,
      },
    };
  }
  const type = catalog.event_types.find((one) => one.name === form.eventType);
  return {
    ...common,
    source: { kind: "event", event_type: form.eventType, filter: form.terms.map((term) => ({ attribute: term.attribute, op: term.op, value: termValue(term, type) })) },
  };
}

/** What a rule cannot be saved without. The package says the rest, at the field. */
export function formProblem(form: RuleForm, catalog: Catalog): string | null {
  if (form.name.trim() === "") return "Nazwij regułę.";
  if (form.kind === "condition" && form.tool === "") return "Wybierz, co sprawdzać.";
  if (form.kind === "condition" && form.threshold.trim() === "") return "Podaj próg.";
  if (form.kind === "event" && form.eventType === "") return "Wybierz zdarzenie.";
  if (form.destination === "" && !form.push && form.automation === null) return "Reguła nikogo nie powiadomi: włącz push albo wybierz adresata Telegrama.";
  if (form.destination !== "" && form.bot === "" && botsOf(form.destination, catalog).length > 1) return "Wybierz bota, którym ma przyjść alert.";
  return null;
}

/** What the alarm switch should say: where this phone can only give a loud push, and a rule that rings on every fire. */
export function alarmNote(state: AlarmState, mode: Mode): string | null {
  if (state === "denied") return "Alarmy są wyłączone w Ustawieniach — przyjdzie tylko głośny push.";
  if (state === "unsupported") return "Alarmy działają od iOS 26 — tu przyjdzie tylko głośny push.";
  if (mode === "repeat") return "Alarm zadzwoni przy każdym odpaleniu — rozważ regułę jednorazową.";
  return null;
}

/** What the push switch should say before the rule is saved: a push without keys or without a phone tells nobody. */
export function pushNote(catalog: Catalog): string | null {
  if (!catalog.pushing) return "Serwer nie ma kluczy APNs — push nie zostanie wysłany.";
  if (catalog.devices === 0) return "Żaden telefon nie jest zarejestrowany — push nie ma dokąd dojść.";
  return null;
}

const CONDITION_RESERVED = ["rule", "value", "threshold", "comparison", "tool", "field"];
const EVENT_RESERVED = ["rule", "text", "type"];

/** The names a template of this rule can fill. */
export function templateSlots(form: RuleForm, catalog: Catalog): string[] {
  if (form.kind === "condition") {
    const given = argumentFields(catalog.tools.find((one) => one.name === form.tool), catalog.symbols).map((field) => field.name);
    return [...CONDITION_RESERVED, ...given.filter((name) => !CONDITION_RESERVED.includes(name))];
  }
  const names = Object.keys(attributesOf(catalog.event_types.find((one) => one.name === form.eventType)));
  return [...EVENT_RESERVED, ...names.filter((name) => !EVENT_RESERVED.includes(name))];
}

/** The message as it would read, an example in every slot — the same `{slot}` substitution the package makes. */
export function previewOf(form: RuleForm, catalog: Catalog): string {
  const values: Record<string, string> = {};
  if (form.kind === "condition") {
    for (const field of argumentFields(catalog.tools.find((one) => one.name === form.tool), catalog.symbols)) values[field.name] = form.args[field.name] || `‹${field.name}›`;
    Object.assign(values, {
      rule: form.name || "‹nazwa›",
      value: form.threshold || "‹wartość›",
      threshold: form.threshold || "‹próg›",
      comparison: COMPARISON_LABEL[form.comparison],
      tool: form.tool,
      field: form.fieldPath,
    });
  } else {
    const type = catalog.event_types.find((one) => one.name === form.eventType);
    for (const name of Object.keys(attributesOf(type))) values[name] = type?.seen[name]?.[0] ?? `‹${name}›`;
    Object.assign(values, { rule: form.name || "‹nazwa›", text: "‹treść od producenta›", type: form.eventType });
  }
  const template = form.template.trim() === "" ? (form.kind === "condition" ? "{rule}: {value}" : "{text}") : form.template;
  return template.replace(/\{([^{}]*)\}/g, (_, slot: string) => values[slot.trim()] ?? "");
}

/** The defects that belong to a field, its own and those of anything inside it. */
export const defectsAt = (defects: Defect[], field: string): Defect[] => defects.filter((one) => one.field === field || one.field.startsWith(`${field}.`));

/** A rule's source in one line, for its row. */
export function describeSource(source: Rule["source"]): string {
  const formula = formulaOf(source);
  if (formula !== null && source.kind === "condition") {
    return `${formula.symbol} · ${formula.resolution} · ${formula.text} ${COMPARISON_SIGN[source.comparison]} ${source.threshold}`;
  }
  if (source.kind === "condition" && source.tool_name === DRAWING_TOOL) {
    const given = source.arguments ?? {};
    return `${String(given.symbol)} · rysunek ${String(given.drawing_id)} · ${source.field_path} ${COMPARISON_SIGN[source.comparison]} ${source.threshold}`;
  }
  if (source.kind === "condition") {
    const given = Object.values(source.arguments ?? {}).map(String).join(" ");
    return `${given ? `${given} · ` : ""}${source.field_path} ${COMPARISON_LABEL[source.comparison]} ${source.threshold}`;
  }
  const terms = (source.filter ?? []).map((term) => `${term.attribute} ${OP_LABEL[term.op]} ${Array.isArray(term.value) ? term.value.join(", ") : String(term.value)}`);
  return `${source.event_type}${terms.length ? ` — ${terms.join(" i ")}` : ""}`;
}

/** Which ways a rule tells, in words. */
export function channelsOf(rule: Pick<Rule, "destination" | "bot" | "push_enabled">): string {
  const telegram = rule.destination === null ? null : `Telegram: ${rule.destination}${rule.bot ? ` (@${rule.bot})` : ""}`;
  return [rule.push_enabled ? "push" : null, telegram].filter(Boolean).join(" + ") || "nikt";
}

export const FIRE_LABEL: Record<Schemas["FireOut"]["state"], string> = {
  pending: "czeka",
  delivered: "dotarła",
  refused: "odrzucona",
  abandoned: "porzucona",
  throttled: "zdławiona",
  undeliverable: "nie do doręczenia",
};

/** What a fire did with its rule's automation, for the history; empty for a rule that starts none. */
export function automationLine(fire: Schemas["FireOut"]): string {
  if (fire.automation_state === "started") return ` · bieg${fire.automation_run_id == null ? "" : ` #${fire.automation_run_id}`} uruchomiony`;
  if (fire.automation_state === "refused") return ` · bieg odrzucony (${fire.automation_reason ?? ""})`;
  return "";
}

export const PUSH_LABEL: Record<NonNullable<Schemas["FireOut"]["push_state"]>, string> = {
  pending: "czeka",
  delivered: "dotarł",
  failed: "nieudany",
  undeliverable: "nie do wysłania",
};

export const CHECK_LABEL: Record<Schemas["CheckOut"]["outcome"], string> = {
  unavailable: "nie odczytała wartości",
  refused: "narzędzie odmówiło",
  cooldown: "próg w czasie martwym",
};
