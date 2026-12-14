import { useState } from "react";
import { useRead } from "../data/query";
import { Button } from "../ui/Button";
import { formatInstant } from "../ui/formatTime";
import { UnreachableNotice } from "../ui/UnreachableNotice";
import { Refused, type Hint, type Question, type QuestionsApi, type QuestionsOf } from "./automationsApi";

/**
 * What runs asked the operator, and the hints for an automation's next run. An answer changes nothing but what the next
 * run reads, so it may change until a completed run received it; the package says when it may not, and why.
 */

const NO_QUESTIONS: Question[] = [];
const NO_HINTS: Hint[] = [];
const FIELD = "rounded border border-border bg-panel px-2 py-1 text-sm text-ink";

const at = (iso: string) => formatInstant(new Date(iso).getTime() / 1000);

/** An answered question whose answer a completed run already received, an expired one and a withdrawn one are read only. */
function mayChange(question: Question): boolean {
  return question.received_by_run === null && (["open", "answered", "skipped"] as const).some((s) => s === question.state);
}

function answerText(question: Question): string {
  if (question.state === "skipped") return `skipped — the run takes the default: ${question.default_answer}`;
  const chosen = question.answer_option === null ? null : question.options[question.answer_option];
  return [chosen, question.answer_text].filter(Boolean).join(" — ");
}

function failure(cause: unknown): string[] {
  if (cause instanceof Refused) return cause.reasons.length > 0 ? cause.reasons : [cause.message];
  return [cause instanceof Error ? cause.message : "the package did not answer"];
}

function QuestionCard({ api, question, onChanged }: { api: QuestionsApi; question: Question; onChanged(): void }) {
  const [option, setOption] = useState<number | null>(question.answer_option);
  const [text, setText] = useState(question.answer_text ?? "");
  const [busy, setBusy] = useState(false);
  const [reasons, setReasons] = useState<string[]>([]);
  const editable = mayChange(question);

  async function act(action: (signal: AbortSignal) => Promise<unknown>) {
    setBusy(true);
    setReasons([]);
    try {
      await action(new AbortController().signal);
      onChanged();
    } catch (cause) {
      setReasons(failure(cause));
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="space-y-1 rounded border border-border p-2" aria-label={question.text}>
      <p className="text-sm text-ink">{question.text}</p>
      <p className="text-xs text-ink-faint">
        run #{question.run_id} · {at(question.created_at)} · {question.state}
        {question.state === "open" ? ` until ${at(question.expires_at)}` : ""} · default: {question.default_answer}
      </p>
      {question.state !== "open" && answerText(question) && (
        <p className="text-xs text-ink-muted">answer: {answerText(question)}</p>
      )}
      {question.received_by_run !== null && (
        <p className="text-xs text-ink-muted">received by run #{question.received_by_run}</p>
      )}
      {editable && (
        <div className="space-y-1">
          {question.options.map((o, i) => (
            <label key={i} className="flex items-center gap-2 text-sm text-ink">
              <input type="radio" name={`question-${question.id}`} checked={option === i} onChange={() => setOption(i)} />
              {o}
            </label>
          ))}
          <textarea
            aria-label="Your answer"
            className={`${FIELD} w-full`}
            rows={2}
            value={text}
            placeholder={question.options.length > 0 ? "and/or in your words" : "your answer"}
            onChange={(e) => setText(e.target.value)}
          />
          <div className="flex gap-2">
            <Button size="xs" tone="primary" disabled={busy}
              onClick={() => void act((s) => api.answer(question.id, { option, text: text.trim() || null }, s))}>
              Answer
            </Button>
            <Button size="xs" tone="muted" disabled={busy} onClick={() => void act((s) => api.skip(question.id, s))}>
              Skip
            </Button>
          </div>
        </div>
      )}
      {reasons.length > 0 && (
        <ul role="alert" className="text-xs text-critical">
          {reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
    </li>
  );
}

function Hints({ api, automation }: { api: QuestionsApi; automation: string }) {
  const [text, setText] = useState("");
  const [reasons, setReasons] = useState<string[]>([]);
  const hints = useRead<Hint[]>({
    key: ["automations", "hints", automation],
    read: (signal) => api.hints(automation, signal),
    initial: NO_HINTS,
    fallbackMessage: "could not read the hints",
  });

  async function act(action: (signal: AbortSignal) => Promise<unknown>) {
    setReasons([]);
    try {
      await action(new AbortController().signal);
      hints.reload();
      return true;
    } catch (cause) {
      setReasons(failure(cause));
      return false;
    }
  }

  return (
    <div className="space-y-1">
      <h3 className="text-xs uppercase tracking-wide text-ink-faint">Hints for the next run</h3>
      {hints.status === "error" && <UnreachableNotice onRetry={hints.reload}>{hints.error}</UnreachableNotice>}
      <ul className="space-y-1">
        {hints.value.map((h) => (
          <li key={h.id} className="flex items-baseline gap-2 text-sm text-ink">
            <span className="flex-1">{h.text}</span>
            <span className="text-xs text-ink-faint">{h.taken_by_run === null ? at(h.created_at) : `run #${h.taken_by_run} reading`}</span>
            <Button size="2xs" tone="critical" onClick={() => void act((s) => api.deleteHint(h.id, s))}>Delete</Button>
          </li>
        ))}
      </ul>
      <div className="flex gap-2">
        <input aria-label="Hint" className={`${FIELD} flex-1`} value={text} placeholder="a direction for the next run"
          onChange={(e) => setText(e.target.value)} />
        <Button size="xs" disabled={text.trim() === ""}
          onClick={() => void act((s) => api.saveHint(automation, text.trim(), s)).then((ok) => ok && setText(""))}>
          Save hint
        </Button>
      </div>
      {reasons.length > 0 && (
        <ul role="alert" className="text-xs text-critical">
          {reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function QuestionsPanel({ api, of, onChanged }: { api: QuestionsApi; of: QuestionsOf; onChanged?(): void }) {
  const questions = useRead<Question[]>({
    key: ["automations", "questions", of],
    read: (signal) => api.questions(of, signal),
    initial: NO_QUESTIONS,
    fallbackMessage: "could not read the questions",
    pollMs: 30_000,
  });
  const changed = () => {
    questions.reload();
    onChanged?.();
  };
  return (
    <section aria-label="Questions" className="space-y-2">
      {questions.status === "error" && <UnreachableNotice onRetry={questions.reload}>{questions.error}</UnreachableNotice>}
      {questions.status === "ready" && questions.value.length === 0 && (
        <p className="text-xs text-ink-muted">{"runId" in of ? "This run asked nothing." : "No questions yet."}</p>
      )}
      <ul className="space-y-2">
        {questions.value.map((q) => (
          // Keyed by what was answered too, so a card the package changed starts from the package's answer.
          <QuestionCard key={`${q.id}-${q.answered_at ?? ""}-${q.state}`} api={api} question={q} onChanged={changed} />
        ))}
      </ul>
      {"automation" in of && <Hints api={api} automation={of.automation} />}
    </section>
  );
}
