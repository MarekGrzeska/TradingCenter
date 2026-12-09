// One rule on the phone: written, changed or removed through the alerts package's own contract, from its catalogue, with a
// sentence that fills the form and the rule's recent history (spec ios-alerts). A refusal keeps the sheet open, each reason
// beside its field.
import { useState, type ReactNode } from "react";
import { Pressable, ScrollView, Switch, Text, TextInput, View } from "react-native";
import { alarmState, requestAlarm, type AlarmState } from "../alarm/alarm.ts";
import { ApiError, type Http } from "../api/http.ts";
import { Sheet } from "../chart/Sheets.tsx";
import { Badge, useRead } from "../components/lists.tsx";
import { Button } from "../components/ui.tsx";
import type { components } from "../data/contract.alerts.generated.ts";
import { writeErrorText } from "../query.ts";
import { dayAndClock } from "../signals/format.ts";
import { colors, radius, space, type } from "../theme.ts";
import {
  argumentFields,
  attributeKind,
  attributesOf,
  authorBadge,
  automationLine,
  blankForm,
  botsOf,
  CHECK_LABEL,
  COMPARISON_LABEL,
  defectsAt,
  filterableAttributes,
  FIRE_LABEL,
  FORMULA_TOOL,
  formFrom,
  formProblem,
  inputFrom,
  isAgentTool,
  lastValueOf,
  OP_LABEL,
  offeredTools,
  opsFor,
  previewOf,
  PUSH_LABEL,
  pushNote,
  alarmNote,
  recipientNames,
  templateSlots,
  type Catalog,
  type Comparison,
  type Defect,
  type Rule,
  type RuleForm,
  type TermForm,
} from "./form.ts";

type History = components["schemas"]["HistoryOut"];
type Draft = components["schemas"]["DraftOut"];

const field = { backgroundColor: colors.surface2, color: colors.text, borderRadius: radius.small, padding: space.m, fontSize: 16 } as const;
const COMPARISONS: Comparison[] = ["gt", "gte", "lt", "lte", "eq"];

function Chip({ label, on, onPress, disabled }: { label: string; on: boolean; onPress(): void; disabled?: boolean }) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ selected: on, disabled: Boolean(disabled) }}
      disabled={disabled}
      onPress={onPress}
      style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: space.m, borderRadius: radius.chip, backgroundColor: on ? colors.surface2 : "transparent", borderWidth: 1, borderColor: on ? colors.accent : colors.surface2, opacity: disabled ? 0.45 : 1 }}
    >
      <Text style={{ ...type.small, color: on ? colors.accent : colors.text, fontWeight: on ? "700" : "400" }}>{label}</Text>
    </Pressable>
  );
}

function Chips<T extends string>({ options, value, onChange, label }: { options: { value: T; label: string }[]; value: T; onChange(value: T): void; label?(value: T): string }) {
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: space.s }}>
      {options.map((o) => <Chip key={o.value} label={label ? label(o.value) : o.label} on={o.value === value} onPress={() => onChange(o.value)} />)}
    </ScrollView>
  );
}

function Labelled({ label, defects, hint, children }: { label: string; defects?: Defect[]; hint?: string | null; children: ReactNode }) {
  return (
    <View style={{ gap: space.xs }}>
      <Text style={{ ...type.kicker, color: colors.muted }}>{label}</Text>
      {children}
      {hint ? <Text style={{ ...type.small, color: colors.warn }}>{hint}</Text> : null}
      {(defects ?? []).map((d) => <Text key={`${d.field}-${d.message}`} accessibilityRole="alert" style={{ ...type.small, color: colors.down }}>{d.message}</Text>)}
    </View>
  );
}

function Term({ term, catalog, eventType, defects, onChange, onRemove }: { term: TermForm; catalog: Catalog; eventType: string; defects: Defect[]; onChange(term: TermForm): void; onRemove(): void }) {
  const announced = catalog.event_types.find((one) => one.name === eventType);
  const kind = attributeKind(attributesOf(announced)[term.attribute]);
  const seen = announced?.seen[term.attribute] ?? [];
  return (
    <View style={{ gap: space.s, padding: space.m, borderRadius: radius.small, backgroundColor: colors.bg }}>
      <Chips options={filterableAttributes(announced).map((name) => ({ value: name, label: name }))} value={term.attribute} onChange={(attribute) => onChange({ attribute, op: opsFor(attributeKind(attributesOf(announced)[attribute]))[0] ?? "eq", value: "" })} />
      <Chips options={opsFor(kind).map((op) => ({ value: op, label: OP_LABEL[op] }))} value={term.op} onChange={(op) => onChange({ ...term, op })} />
      {kind === "boolean" ? (
        <Chips options={[{ value: "true", label: "tak" }, { value: "false", label: "nie" }]} value={term.value === "false" ? "false" : "true"} onChange={(value) => onChange({ ...term, value })} />
      ) : (
        <>
          {seen.length === 0 ? null : <Chips options={seen.map((one) => ({ value: one, label: one }))} value={term.value} onChange={(value) => onChange({ ...term, value: term.op === "in" && term.value.trim() !== "" ? `${term.value}, ${value}` : value })} />}
          <TextInput accessibilityLabel={`Wartość ${term.attribute}`} placeholder={term.op === "in" ? "wartości po przecinku" : seen.length ? "albo inna wartość" : "wartość"} placeholderTextColor={colors.muted} autoCorrect={false} keyboardType={kind === "number" && term.op !== "in" ? "decimal-pad" : "default"} value={term.value} onChangeText={(value) => onChange({ ...term, value })} style={field} />
        </>
      )}
      {defects.map((d) => <Text key={d.message} accessibilityRole="alert" style={{ ...type.small, color: colors.down }}>{d.message}</Text>)}
      <Button label="Usuń warunek" tone="plain" onPress={onRemove} />
    </View>
  );
}

function RuleHistory({ http, ruleId }: { http: Http; ruleId: number }) {
  const history = useRead<History>(http, `/alerts/rules/${ruleId}/history`);
  if (history.data === undefined) return <Text style={{ ...type.small, color: colors.muted }}>{history.isError ? "Historia nie dała się odczytać." : "Czytam historię…"}</Text>;
  const fires = history.data.fires.slice(0, 10);
  const checks = history.data.checks.slice(0, 5);
  return (
    <View style={{ gap: space.s }}>
      {fires.length === 0 && checks.length === 0 ? <Text style={{ ...type.small, color: colors.muted }}>Reguła jeszcze nie odpaliła.</Text> : null}
      {fires.map((fire, i) => (
        <View key={`f${i}`} style={{ gap: 2 }}>
          <Text style={{ ...type.small, color: colors.text }} numberOfLines={2}>{fire.text}</Text>
          <Text style={{ ...type.small, color: colors.muted }}>
            {dayAndClock(fire.at)} · {FIRE_LABEL[fire.state]}{fire.reason ? ` (${fire.reason})` : ""}
            {fire.push_state == null ? "" : ` · push: ${PUSH_LABEL[fire.push_state]}${fire.push_reason ? ` (${fire.push_reason})` : ""}`}
            {automationLine(fire)}
          </Text>
        </View>
      ))}
      {checks.map((check, i) => (
        <Text key={`c${i}`} style={{ ...type.small, color: colors.warn }}>{dayAndClock(check.at)} · {CHECK_LABEL[check.outcome]}: {check.reason}</Text>
      ))}
    </View>
  );
}

async function removeRule(http: Http, rule: Rule): Promise<string> {
  await http.json<void>(`/alerts/rules/${rule.id}`, { method: "DELETE" });
  return `Reguła „${rule.name}” usunięta.`;
}

/** The removal asked for from the list's trash icon: the same DELETE as in the rule's sheet, confirmed first. */
export function RemoveRuleSheet({ http, rule, onClose, onDone }: { http: Http; rule: Rule; onClose(): void; onDone(notice: string): void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const remove = async () => {
    setBusy(true);
    setError(null);
    try {
      onDone(await removeRule(http, rule));
    } catch (cause) {
      setError(writeErrorText(cause));
      setBusy(false);
    }
  };
  return (
    <Sheet title="Usuń regułę" onClose={onClose}>
      <Text style={{ ...type.body, color: colors.muted }}>{`„${rule.name}” zniknie razem z historią odpaleń.`}</Text>
      {error === null ? null : <Text accessibilityRole="alert" style={{ ...type.small, color: colors.down }}>{error}</Text>}
      <Button label={busy ? "Usuwam…" : "Usuń na pewno"} tone="danger" disabled={busy} onPress={() => void remove()} />
      <Button label="Zostaw" tone="plain" disabled={busy} onPress={onClose} />
    </Sheet>
  );
}

export function RuleSheet({ http, catalog, rule, now = () => new Date(), onClose, onDone }: { http: Http; catalog: Catalog; rule: Rule | null; now?: () => Date; onClose(): void; onDone(notice: string): void }) {
  const [form, setForm] = useState<RuleForm>(() => (rule === null ? blankForm(catalog) : formFrom(rule, catalog)));
  const [defects, setDefects] = useState<Defect[]>(rule?.defects ?? []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sentence, setSentence] = useState("");
  const [understood, setUnderstood] = useState<string[]>([]);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const change = (patch: Partial<RuleForm>) => setForm((current) => ({ ...current, ...patch }));
  const [alarm, setAlarm] = useState<AlarmState>(alarmState);
  const switchAlarm = (on: boolean) => {
    change({ alarm: on });
    // Asked the first time it matters; the answer never stops the rule from being saved.
    if (on && alarm === "undetermined") void requestAlarm().then(setAlarm, () => undefined);
  };
  const at = (name: string) => defectsAt(defects, name);
  const problem = formProblem(form, catalog);
  const tools = offeredTools(catalog, form);
  const formula = form.tool === FORMULA_TOOL;
  const badge = rule === null ? null : authorBadge(rule, dayAndClock);
  const reading = rule === null ? null : lastValueOf(rule, now());
  const tool = catalog.tools.find((one) => one.name === form.tool);
  const eventType = catalog.event_types.find((one) => one.name === form.eventType);
  const bots = botsOf(form.destination, catalog);

  const act = async (work: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (cause) {
      if (cause instanceof ApiError && cause.defects.length > 0) setDefects(cause.defects);
      setError(writeErrorText(cause));
    } finally {
      setBusy(false);
    }
  };

  const save = () =>
    act(async () => {
      const body = inputFrom(form, catalog);
      if (rule === null) await http.json<Rule>("/alerts/rules", { method: "POST", body });
      else await http.json<Rule>(`/alerts/rules/${rule.id}`, { method: "PUT", body });
      onDone(rule === null ? `Reguła „${body.name}” zapisana.` : `Reguła „${body.name}” zmieniona.`);
    });

  const remove = () =>
    act(async () => {
      if (rule === null) return;
      onDone(await removeRule(http, rule));
    });

  const draft = () =>
    act(async () => {
      const proposed = await http.json<Draft>("/alerts/drafts", { method: "POST", body: { sentence: sentence.trim(), push_enabled: form.push, ...(rule === null ? {} : { rule_id: rule.id }) } });
      setDefects(proposed.defects);
      setUnderstood([proposed.understood, ...proposed.notes].filter(Boolean));
      // The alarm is the operator's switch, as push is: a sentence does not turn it off.
      if (proposed.rule !== null && proposed.rule !== undefined) {
        const filled = formFrom(proposed.rule, catalog);
        setForm((current) => ({ ...filled, alarm: current.alarm }));
      }
    });

  return (
    <Sheet title={rule === null ? "Nowa reguła" : rule.name} onClose={onClose}>
      {badge === null ? null : (
        <View style={{ flexDirection: "row", alignItems: "center", gap: space.s }}>
          <Badge label={badge.label} />
          <Text style={{ ...type.small, color: colors.muted, flexShrink: 1 }}>{badge.detail}</Text>
        </View>
      )}
      {reading === null ? null : <Text style={{ ...type.small, color: reading.stale ? colors.warn : colors.muted }}>{reading.text}</Text>}
      {catalog.drafting ? (
        <Labelled label="Opisz zdaniem" defects={at("sentence")}>
          <TextInput accessibilityLabel="Zdanie" placeholder="np. US100 poniżej 20000, powiedz raz" placeholderTextColor={colors.muted} multiline value={sentence} onChangeText={setSentence} editable={!busy} style={field} />
          <Button label={busy ? "Czekam…" : "Wypełnij ze zdania"} tone="plain" disabled={busy || sentence.trim().length < 3} onPress={() => void draft()} />
          {understood.map((line) => <Text key={line} style={{ ...type.small, color: colors.muted }}>{line}</Text>)}
        </Labelled>
      ) : null}

      <Labelled label="Nazwa" defects={at("name")}>
        <TextInput accessibilityLabel="Nazwa reguły" placeholder="US100 pod 20000" placeholderTextColor={colors.muted} value={form.name} onChangeText={(name) => change({ name })} editable={!busy} style={field} />
      </Labelled>

      <Labelled label="Co obserwować">
        <View style={{ flexDirection: "row", gap: space.s }}>
          <Chip label="Wartość" on={form.kind === "condition"} disabled={tools.length === 0} onPress={() => change({ kind: "condition" })} />
          <Chip label="Zdarzenie" on={form.kind === "event"} disabled={catalog.event_types.length === 0} onPress={() => change({ kind: "event" })} />
        </View>
      </Labelled>

      {form.kind === "condition" ? (
        <>
          <Labelled label="Narzędzie" defects={at("source.tool_name")} hint={tool?.description.split("\n")[0] ?? null}>
            {isAgentTool(form.tool) ? (
              <Text style={{ ...type.body, color: colors.text }}>{form.tool}</Text>
            ) : (
              <Chips options={tools.map((one) => ({ value: one.name, label: one.name }))} value={form.tool} onChange={(name) => change({ tool: name, args: {}, fieldPath: catalog.tools.find((one) => one.name === name)?.number_fields[0] ?? "" })} />
            )}
          </Labelled>
          {argumentFields(tool, catalog.symbols).map((arg) => (
            <Labelled key={arg.name} label={`${arg.name}${arg.required ? "" : " (opcjonalnie)"}`} defects={at(`source.arguments.${arg.name}`)}>
              {formula && arg.name === "formula" ? (
                <>
                  <Text accessibilityLabel="Formuła" selectable style={{ ...field, fontFamily: "Menlo" }}>{form.args.formula ?? ""}</Text>
                  <Text style={{ ...type.small, color: colors.muted }}>Formułę pisze agent: zmień ją zdaniem albo w rozmowie.</Text>
                </>
              ) : arg.kind === "symbol" || arg.kind === "choice" ? (
                <Chips options={arg.choices.map((one) => ({ value: one, label: one }))} value={form.args[arg.name] ?? ""} onChange={(value) => change({ args: { ...form.args, [arg.name]: value } })} />
              ) : (
                <TextInput accessibilityLabel={arg.name} placeholder={arg.description} placeholderTextColor={colors.muted} autoCorrect={false} autoCapitalize="none" keyboardType={arg.kind === "number" ? "decimal-pad" : "default"} value={form.args[arg.name] ?? ""} onChangeText={(value) => change({ args: { ...form.args, [arg.name]: value } })} style={field} />
              )}
            </Labelled>
          ))}
          {at("source.arguments").filter((d) => d.field === "source.arguments").map((d) => <Text key={d.message} accessibilityRole="alert" style={{ ...type.small, color: colors.down }}>{d.message}</Text>)}
          <Labelled label="Pole wyniku" defects={at("source.field_path")}>
            <Chips options={(tool?.number_fields ?? []).map((one) => ({ value: one, label: one }))} value={form.fieldPath} onChange={(fieldPath) => change({ fieldPath })} />
          </Labelled>
          <Labelled label="Gdy wartość jest" defects={[...at("source.comparison"), ...at("source.threshold")]}>
            <Chips options={COMPARISONS.map((one) => ({ value: one, label: COMPARISON_LABEL[one] }))} value={form.comparison} onChange={(comparison) => change({ comparison })} />
            <TextInput accessibilityLabel="Próg" placeholder="próg" placeholderTextColor={colors.muted} keyboardType="decimal-pad" value={form.threshold} onChangeText={(threshold) => change({ threshold })} style={field} />
          </Labelled>
          <Labelled label="Sprawdzaj co (s)" defects={at("source.poll_interval_seconds")}>
            <TextInput accessibilityLabel="Interwał w sekundach" keyboardType="number-pad" value={form.interval} onChangeText={(interval) => change({ interval })} style={field} />
          </Labelled>
        </>
      ) : (
        <>
          <Labelled label="Zdarzenie" defects={at("source.event_type")} hint={eventType?.description ?? null}>
            <Chips options={catalog.event_types.map((one) => ({ value: one.name, label: one.name }))} value={form.eventType} onChange={(name) => change({ eventType: name, terms: [] })} />
          </Labelled>
          <Labelled label="Warunki (wszystkie naraz)">
            {form.terms.length === 0 ? <Text style={{ ...type.small, color: colors.muted }}>Bez warunków — każde takie zdarzenie.</Text> : null}
            {form.terms.map((term, i) => (
              <Term key={i} term={term} catalog={catalog} eventType={form.eventType} defects={at(`source.filter.${i}`)} onChange={(next) => change({ terms: form.terms.map((one, j) => (j === i ? next : one)) })} onRemove={() => change({ terms: form.terms.filter((_, j) => j !== i) })} />
            ))}
            {filterableAttributes(eventType).length === 0 ? null : (
              <Button
                label="Dodaj warunek"
                tone="plain"
                onPress={() => {
                  const attribute = filterableAttributes(eventType)[0] ?? "";
                  change({ terms: [...form.terms, { attribute, op: opsFor(attributeKind(attributesOf(eventType)[attribute]))[0] ?? "eq", value: "" }] });
                }}
              />
            )}
          </Labelled>
        </>
      )}

      <Labelled label="Kanały" defects={[...at("destination"), ...at("bot")]}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: space.m, minHeight: 44 }}>
          <Text style={{ ...type.body, color: colors.text, flex: 1 }}>Push na ten telefon</Text>
          <Switch accessibilityLabel="Push" value={form.push} onValueChange={(push) => change({ push, ...(push ? {} : { alarm: false }) })} />
        </View>
        {form.push && pushNote(catalog) !== null ? <Text style={{ ...type.small, color: colors.warn }}>{pushNote(catalog)}</Text> : null}
        {form.push ? (
          <View style={{ flexDirection: "row", alignItems: "center", gap: space.m, minHeight: 44 }}>
            <Text style={{ ...type.body, color: colors.text, flex: 1 }}>Alarm — dzwoni jak budzik</Text>
            <Switch accessibilityLabel="Alarm" value={form.alarm} onValueChange={switchAlarm} />
          </View>
        ) : null}
        {form.push && form.alarm && alarmNote(alarm, form.mode) !== null ? (
          <Text style={{ ...type.small, color: colors.warn }}>{alarmNote(alarm, form.mode)}</Text>
        ) : null}
        <Text style={{ ...type.small, color: colors.muted }}>Telegram</Text>
        <Chips options={[{ value: "", label: "bez Telegrama" }, ...recipientNames(catalog).map((name) => ({ value: name, label: name }))]} value={form.destination} onChange={(destination) => change({ destination, bot: botsOf(destination, catalog)[0]?.name ?? "" })} />
        {bots.length > 1 ? <Chips options={bots.map((one) => ({ value: one.name, label: `@${one.name}${one.receives ? "" : " (nie odbiera)"}` }))} value={form.bot} onChange={(bot) => change({ bot })} /> : null}
        {form.destination !== "" && !catalog.gateway ? <Text style={{ ...type.small, color: colors.warn }}>Proces nie ma bramy Telegrama — przez Telegram nic nie dotrze.</Text> : null}
      </Labelled>

      <Labelled label="Rytm" defects={[...at("cooldown_seconds"), ...at("max_per_hour")]}>
        <View style={{ flexDirection: "row", gap: space.s }}>
          <Chip label="Za każdym razem" on={form.mode === "repeat"} onPress={() => change({ mode: "repeat" })} />
          <Chip label="Raz" on={form.mode === "once"} onPress={() => change({ mode: "once" })} />
        </View>
        <TextInput accessibilityLabel="Czas martwy w sekundach" placeholder={`czas martwy w s (puste: ${form.kind === "condition" ? 900 : 0})`} placeholderTextColor={colors.muted} keyboardType="number-pad" value={form.cooldown} onChangeText={(cooldown) => change({ cooldown })} style={field} />
        <TextInput accessibilityLabel="Najwyżej na godzinę" placeholder="najwyżej wiadomości na godzinę (puste: domyślnie)" placeholderTextColor={colors.muted} keyboardType="number-pad" value={form.maxPerHour} onChangeText={(maxPerHour) => change({ maxPerHour })} style={field} />
      </Labelled>

      <Labelled label="Treść" defects={at("template")} hint={null}>
        <TextInput accessibilityLabel="Szablon treści" placeholder="puste: treść domyślna" placeholderTextColor={colors.muted} autoCorrect={false} multiline value={form.template} onChangeText={(template) => change({ template })} style={field} />
        <Text style={{ ...type.small, color: colors.muted }}>{templateSlots(form, catalog).map((one) => `{${one}}`).join(" ")}</Text>
        <Text accessibilityLabel="Podgląd treści" style={{ ...type.small, color: colors.text }}>{previewOf(form, catalog)}</Text>
      </Labelled>

      {error === null ? null : <Text accessibilityRole="alert" style={{ ...type.small, color: colors.down }}>{error}</Text>}
      {problem === null ? null : <Text style={{ ...type.small, color: colors.muted }}>{problem}</Text>}
      <Button label={busy ? "Zapisuję…" : "Zapisz"} disabled={busy || problem !== null} onPress={() => void save()} />

      {rule === null ? null : (
        <>
          <Text accessibilityRole="header" style={{ ...type.kicker, color: colors.muted, marginTop: space.m }}>Historia</Text>
          <RuleHistory http={http} ruleId={rule.id} />
          {confirmDelete ? (
            <>
              <Text style={{ ...type.body, color: colors.muted }}>{`„${rule.name}” zniknie razem z historią odpaleń.`}</Text>
              <Button label={busy ? "Usuwam…" : "Usuń na pewno"} tone="danger" disabled={busy} onPress={() => void remove()} />
              <Button label="Zostaw" tone="plain" disabled={busy} onPress={() => setConfirmDelete(false)} />
            </>
          ) : (
            <Button label="Usuń regułę" tone="danger" disabled={busy} onPress={() => setConfirmDelete(true)} />
          )}
        </>
      )}
    </Sheet>
  );
}
