// Automatyzacje: what exists, its runs and their artifacts; run and cancel after Face ID. No automation or skill is written
// here — that is the terminal's and the conversation's (spec ios-automations).
import { Ionicons } from "@expo/vector-icons";
import { useState } from "react";
import { Modal, Pressable, ScrollView, Switch, Text, TextInput, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { authenticateWithDevice, type Authenticate, guardedWrite, WriteBlocked } from "../access/guard.ts";
import { ApiError, classify, type Http } from "../api/http.ts";
import { ArtifactPreview } from "../artifacts/ArtifactsPane.tsx";
import { Reading, Row, SectionTitle, useRead } from "../components/lists.tsx";
import { Body, Button, Card, Loading, Problem } from "../components/ui.tsx";
import type { components as Automations } from "../data/contract.automations.generated.ts";
import { isNetworkError, writeErrorText } from "../query.ts";
import { dayAndClock } from "../signals/format.ts";
import { colors, radius, space, type } from "../theme.ts";
import { initialText, prepareInput, questionsBadge, scheduleText, sourceText, statusText } from "./form.ts";
import { Questions } from "./Questions.tsx";

type Automation = Automations["schemas"]["AutomationOut"];
type AutomationList = Automations["schemas"]["AutomationsOut"];
type Runs = Automations["schemas"]["RunsOut"];
type Run = Automations["schemas"]["RunLineOut"];
type Artifacts = Automations["schemas"]["ArtifactsOut"];

const LIST = "/automations/automations";
const notFound = (error: unknown) => error instanceof ApiError && error.status === 404;

function lastRun(run: Run | null): string {
  if (run === null) return "jeszcze nie biegła";
  const when = dayAndClock(run.finished_at ?? run.started_at ?? run.queued_at);
  return `ostatni bieg: ${statusText(run.status)}, ${when}${run.reason ? ` — ${run.reason}` : ""}`;
}

const tone = (run: Run | null) => (run?.status === "failed" || run?.status === "expired" ? colors.down : undefined);

function RunForm({ automation, onRun }: { automation: Automation; onRun(input: Record<string, string | number | boolean>): Promise<void> }) {
  const [texts, setTexts] = useState<Record<string, string>>(() => Object.fromEntries(automation.inputs.map((f) => [f.name, initialText(f)])));
  const [problems, setProblems] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    const prepared = prepareInput(automation.inputs, texts);
    if (!prepared.ok) {
      setProblems(prepared.problems);
      return;
    }
    setProblems({});
    setBusy(true);
    try {
      await onRun(prepared.input);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card style={{ gap: space.s }}>
      {automation.inputs.map((field) => (
        <View key={field.name} style={{ gap: space.xs }}>
          <Text style={{ ...type.small, color: colors.muted }}>{`${field.name}${field.required ? " *" : ""}${field.description ? ` — ${field.description}` : ""}`}</Text>
          {field.type === "boolean" ? (
            <Switch accessibilityLabel={field.name} value={texts[field.name] === "true"} onValueChange={(on) => setTexts((t) => ({ ...t, [field.name]: String(on) }))} />
          ) : (
            <TextInput
              accessibilityLabel={field.name}
              value={texts[field.name] ?? ""}
              onChangeText={(text) => setTexts((t) => ({ ...t, [field.name]: text }))}
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType={field.type === "number" || field.type === "integer" ? "numbers-and-punctuation" : "default"}
              style={{ ...type.body, color: colors.text, backgroundColor: colors.bg, borderRadius: radius.small, padding: space.m }}
            />
          )}
          {problems[field.name] ? <Text style={{ ...type.small, color: colors.down }}>{problems[field.name]}</Text> : null}
        </View>
      ))}
      <Button label="Uruchom" onPress={() => void submit()} disabled={busy} />
    </Card>
  );
}

function Details({ http, automation, writable, authenticate, onChanged, onClose }: { http: Http; automation: Automation; writable: boolean; authenticate: Authenticate; onChanged(): void; onClose(): void }) {
  const name = encodeURIComponent(automation.name);
  const runs = useRead<Runs>(http, `/automations/runs?automation=${name}&limit=20`);
  const artifacts = useRead<Artifacts>(http, `/automations/artifacts?automation=${name}&limit=100`);
  const [notice, setNotice] = useState<string | null>(null);
  // Opened over the details, inside their modal: closing one modal and presenting another in the same update is refused
  // by UIKit while the first is still being dismissed.
  const [preview, setPreview] = useState<number | null>(null);
  const offline = runs.isError && isNetworkError(runs.error);

  const act = async (reason: string, done: string, action: () => Promise<unknown>) => {
    setNotice(null);
    try {
      await guardedWrite({ reason, offline, authenticate }, action);
      setNotice(done);
      void runs.refetch();
    } catch (error) {
      setNotice(error instanceof WriteBlocked ? error.message : `Odmowa: ${writeErrorText(error)}`);
    }
  };
  const saved = (run: Run) => artifacts.data?.artifacts.filter((a) => a.run_id === run.id) ?? [];

  return (
    <Modal animationType="slide" presentationStyle="fullScreen" onRequestClose={onClose}>
      <SafeAreaView style={{ flex: 1, backgroundColor: colors.bg }}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: space.m, padding: space.l }}>
          <Text accessibilityRole="header" numberOfLines={2} style={{ ...type.heading, color: colors.text, flex: 1 }}>{automation.name}</Text>
          <Pressable accessibilityRole="button" accessibilityLabel="Zamknij" onPress={onClose} hitSlop={12}>
            <Ionicons name="close" size={26} color={colors.text} />
          </Pressable>
        </View>
        <ScrollView contentContainerStyle={{ padding: space.l, paddingTop: 0, gap: space.s }}>
          {automation.description ? <Body>{automation.description}</Body> : null}
          <Text style={{ ...type.small, color: colors.muted }}>{`skill ${automation.skill} · ${automation.enabled ? "włączona" : "wyłączona"} · ${scheduleText(automation.schedule)}`}</Text>
          {notice === null ? null : <Text accessibilityRole="alert" style={{ ...type.body, color: colors.warn }}>{notice}</Text>}
          {writable ? (
            <>
              <SectionTitle>Uruchom teraz</SectionTitle>
              <RunForm
                automation={automation}
                onRun={(input) =>
                  act(`Uruchomić „${automation.name}”?`, "Bieg czeka w kolejce.", () => http.json(`/automations/automations/${name}/runs`, { method: "POST", body: { input } }))
                }
              />
            </>
          ) : null}
          <Questions http={http} of={{ automation: automation.name }} writable={writable} onChanged={onChanged} />
          <SectionTitle>Biegi</SectionTitle>
          {runs.data === undefined ? (
            runs.isError ? <Problem kind={classify(runs.error)} onRetry={() => void runs.refetch()} /> : <Loading />
          ) : runs.data.runs.length === 0 ? (
            <Text style={{ ...type.body, color: colors.muted }}>Ta automatyzacja jeszcze nie biegła.</Text>
          ) : (
            runs.data.runs.map((run) => (
              <Card key={run.id} style={{ gap: space.xs }}>
                <Text style={{ ...type.body, color: tone(run) ?? colors.text }}>{`${statusText(run.status)} · ${sourceText(run.source)}`}</Text>
                <Text style={{ ...type.small, color: colors.muted }}>
                  {`w kolejce ${dayAndClock(run.queued_at)}${run.started_at ? ` · start ${dayAndClock(run.started_at)}` : ""}${run.finished_at ? ` · koniec ${dayAndClock(run.finished_at)}` : ""}`}
                </Text>
                {run.reason ? <Text style={{ ...type.small, color: colors.down }}>{run.reason}</Text> : null}
                {run.summary ? <Text style={{ ...type.small, color: colors.text }}>{run.summary}</Text> : null}
                {saved(run).map((a) => (
                  <Row key={a.id} title={a.title} meta="artefakt" onPress={() => setPreview(a.id)} />
                ))}
                {writable && run.status === "queued" ? (
                  <Button label="Anuluj bieg" tone="danger" onPress={() => void act("Anulować bieg w kolejce?", "Bieg anulowany.", () => http.json(`/automations/runs/${run.id}/cancel`, { method: "POST" }))} />
                ) : null}
              </Card>
            ))
          )}
        </ScrollView>
        {preview === null ? null : (
          <ArtifactPreview
            http={http}
            id={preview}
            writable={writable}
            onClose={() => setPreview(null)}
            onGone={() => {
              setPreview(null);
              setNotice("Tego artefaktu już nie ma — został usunięty.");
              void artifacts.refetch();
            }}
          />
        )}
      </SafeAreaView>
    </Modal>
  );
}

export function AutomationsPane({ http, writable = false, authenticate = authenticateWithDevice }: { http: Http; writable?: boolean; authenticate?: Authenticate }) {
  const list = useRead<AutomationList>(http, LIST);
  const [open, setOpen] = useState<string | null>(null);

  if (list.data === undefined && notFound(list.error)) {
    return (
      <View style={{ padding: space.l }}>
        <Card>
          <Body>Pakiet automatyzacji nie jest zamontowany na serwerze, więc nie ma automatyzacji do pokazania.</Body>
        </Card>
      </View>
    );
  }
  const chosen = list.data?.automations.find((a) => a.name === open) ?? null;
  return (
    <>
      <Reading query={list}>
        {(page) => (
          <>
            {page.automations.length === 0 ? <Text style={{ ...type.body, color: colors.muted }}>Nie ma jeszcze automatyzacji. Zakłada je terminal albo agent w rozmowie.</Text> : null}
            {page.automations.map((a) => (
              <Row
                key={a.name}
                title={a.name}
                badge={[a.enabled ? null : "wyłączona", questionsBadge(a.open_questions)].filter(Boolean).join(" · ") || null}
                tone={tone(a.last_run)}
                meta={`${a.skill} · ${scheduleText(a.schedule)}\n${lastRun(a.last_run)}`}
                onPress={() => setOpen(a.name)}
              />
            ))}
          </>
        )}
      </Reading>
      {chosen === null ? null : <Details http={http} automation={chosen} writable={writable} authenticate={authenticate} onChanged={() => void list.refetch()} onClose={() => { setOpen(null); void list.refetch(); }} />}
    </>
  );
}
