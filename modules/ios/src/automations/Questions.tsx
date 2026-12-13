// What runs asked the operator, and the hints for an automation's next run. No Face ID: an answer changes nothing but what
// the next run reads, and the package refuses one a completed run already received (spec strategy-lab).
import { useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { classify, type Http } from "../api/http.ts";
import { SectionTitle, useRead } from "../components/lists.tsx";
import { Button, Card, Loading, Problem } from "../components/ui.tsx";
import type { components as Automations } from "../data/contract.automations.generated.ts";
import { writeErrorText } from "../query.ts";
import { dayAndClock } from "../signals/format.ts";
import { colors, radius, space, type } from "../theme.ts";

type Question = Automations["schemas"]["QuestionOut"];
type QuestionList = Automations["schemas"]["QuestionsOut"];
type HintList = Automations["schemas"]["HintsOut"];

export type QuestionsOf = { automation: string } | { runId: number };

const STATE: Record<Question["state"], string> = {
  open: "czeka na odpowiedź",
  answered: "odpowiedziane",
  skipped: "pominięte",
  expired: "wygasło",
  withdrawn: "wycofane",
};

const FIELD = { ...type.body, color: colors.text, backgroundColor: colors.bg, borderRadius: radius.small, padding: space.m } as const;

const editable = (q: Question) => q.received_by_run === null && (q.state === "open" || q.state === "answered" || q.state === "skipped");

function answered(q: Question): string | null {
  if (q.state === "skipped") return `pominięte — bieg weźmie domyślną: ${q.default_answer}`;
  const parts = [q.answer_option === null ? null : q.options[q.answer_option], q.answer_text].filter(Boolean);
  return parts.length > 0 ? parts.join(" — ") : null;
}

function QuestionCard({ http, question, writable, onChanged }: { http: Http; question: Question; writable: boolean; onChanged(): void }) {
  const [option, setOption] = useState<number | null>(question.answer_option);
  const [text, setText] = useState(question.answer_text ?? "");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  // A failed request keeps what was typed: the operator retries rather than writes it again.
  const send = async (path: string, body?: unknown) => {
    setBusy(true);
    setProblem(null);
    try {
      await http.json(path, { method: "POST", body });
      onChanged();
    } catch (error) {
      setProblem(`Odmowa: ${writeErrorText(error)}`);
    } finally {
      setBusy(false);
    }
  };
  const answer = answered(question);
  return (
    <Card style={{ gap: space.xs }}>
      <Text style={{ ...type.body, color: colors.text }}>{question.text}</Text>
      <Text style={{ ...type.small, color: colors.muted }}>
        {`bieg #${question.run_id} · ${dayAndClock(question.created_at)} · ${STATE[question.state]}${question.state === "open" ? ` do ${dayAndClock(question.expires_at)}` : ""}`}
      </Text>
      <Text style={{ ...type.small, color: colors.muted }}>{`domyślnie: ${question.default_answer}`}</Text>
      {question.state !== "open" && answer ? <Text style={{ ...type.small, color: colors.text }}>{`odpowiedź: ${answer}`}</Text> : null}
      {question.received_by_run !== null ? <Text style={{ ...type.small, color: colors.muted }}>{`odebrał bieg #${question.received_by_run}`}</Text> : null}
      {writable && editable(question) ? (
        <View style={{ gap: space.s }}>
          {question.options.map((o, i) => (
            <Pressable
              key={o}
              accessibilityRole="radio"
              accessibilityLabel={o}
              accessibilityState={{ selected: option === i }}
              onPress={() => setOption(option === i ? null : i)}
              style={{ padding: space.m, borderRadius: radius.small, borderWidth: 1, borderColor: option === i ? colors.accent : colors.surface2 }}
            >
              <Text style={{ ...type.body, color: colors.text }}>{o}</Text>
            </Pressable>
          ))}
          <TextInput accessibilityLabel="Twoja odpowiedź" placeholder="albo własnymi słowami" placeholderTextColor={colors.muted} value={text} onChangeText={setText} multiline style={FIELD} />
          <View style={{ flexDirection: "row", gap: space.s }}>
            <Button label="Odpowiedz" disabled={busy} onPress={() => void send(`/automations/questions/${question.id}/answer`, { option, text: text.trim() || null })} />
            <Button label="Pomiń" tone="plain" disabled={busy} onPress={() => void send(`/automations/questions/${question.id}/skip`)} />
          </View>
        </View>
      ) : null}
      {problem === null ? null : <Text accessibilityRole="alert" style={{ ...type.small, color: colors.down }}>{problem}</Text>}
    </Card>
  );
}

function Hints({ http, automation }: { http: Http; automation: string }) {
  const name = encodeURIComponent(automation);
  const hints = useRead<HintList>(http, `/automations/hints?automation=${name}`);
  const [text, setText] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const act = async (path: string, method: string, body?: unknown) => {
    setProblem(null);
    try {
      await http.json(path, { method, body });
      void hints.refetch();
      return true;
    } catch (error) {
      setProblem(`Odmowa: ${writeErrorText(error)}`);
      return false;
    }
  };
  return (
    <>
      <SectionTitle>Wskazówki na następny bieg</SectionTitle>
      {hints.data?.hints.map((h) => (
        <Card key={h.id} style={{ gap: space.xs }}>
          <Text style={{ ...type.body, color: colors.text }}>{h.text}</Text>
          <Text style={{ ...type.small, color: colors.muted }}>{h.taken_by_run === null ? dayAndClock(h.created_at) : `czyta ją bieg #${h.taken_by_run}`}</Text>
          <Button label="Usuń" tone="danger" onPress={() => void act(`/automations/hints/${h.id}`, "DELETE")} />
        </Card>
      ))}
      <TextInput accessibilityLabel="Wskazówka" placeholder="kierunek dla następnego biegu" placeholderTextColor={colors.muted} value={text} onChangeText={setText} multiline style={FIELD} />
      <Button label="Zapisz wskazówkę" disabled={text.trim() === ""} onPress={() => void act(`/automations/automations/${name}/hints`, "POST", { text: text.trim() }).then((ok) => ok && setText(""))} />
      {problem === null ? null : <Text accessibilityRole="alert" style={{ ...type.small, color: colors.down }}>{problem}</Text>}
    </>
  );
}

export function Questions({ http, of, writable, onChanged }: { http: Http; of: QuestionsOf; writable: boolean; onChanged?(): void }) {
  const query = "automation" in of ? `automation=${encodeURIComponent(of.automation)}` : `run_id=${of.runId}`;
  const questions = useRead<QuestionList>(http, `/automations/questions?${query}`);
  const changed = () => {
    void questions.refetch();
    onChanged?.();
  };
  return (
    <>
      <SectionTitle>Pytania</SectionTitle>
      {questions.data === undefined ? (
        questions.isError ? <Problem kind={classify(questions.error)} onRetry={() => void questions.refetch()} /> : <Loading />
      ) : questions.data.questions.length === 0 ? (
        <Text style={{ ...type.body, color: colors.muted }}>{"runId" in of ? "Ten bieg o nic nie pytał." : "Nie ma pytań."}</Text>
      ) : (
        questions.data.questions.map((q) => (
          <QuestionCard key={`${q.id}-${q.answered_at ?? ""}-${q.state}`} http={http} question={q} writable={writable} onChanged={changed} />
        ))
      )}
      {writable && "automation" in of ? <Hints http={http} automation={of.automation} /> : null}
    </>
  );
}
