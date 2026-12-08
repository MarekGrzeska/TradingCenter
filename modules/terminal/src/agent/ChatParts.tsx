import { Fragment, useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";

import type { AgentEngine, AgentToolCall } from "./agentApi";
import { engineLocked, engineOf, type AgentChatState, type ChatMessage } from "./agentChatStore";
import { MessageBody } from "./MessageBody";
import { ToolCallEntry } from "./ToolCallEntry";
import { canRecord, MAX_RECORDING_SECONDS, startRecording, type Recording } from "./voiceRecorder";

/**
 * The parts of a conversation on screen, shared by the terminal's agent panel and the chat beside a strategy's editor
 * (`terminal-strategies`): what a turn shows is one thing however many places ask it.
 */

/**
 * Built entirely from `state.models` — the terminal must not carry a list of its own. A catalogue that
 * failed to load says so in words rather than falling back to anything baked in here.
 */
export function ModelPicker({
  state,
  onChange,
}: {
  state: AgentChatState;
  onChange: (modelId: string) => void;
}) {
  // Two conversations can be on screen at once — the panel and a strategy's — and an id must name one picker.
  const pickerId = useId();
  if (state.modelsStatus === "unreachable") {
    return (
      <p className="mt-2 text-xs text-critical">
        model picker unavailable — the catalogue could not be read
      </p>
    );
  }

  return (
    <div className="mt-2 flex items-center gap-2">
      <label htmlFor={pickerId} className="text-[11px] text-ink-muted">
        Model
      </label>
      <select
        id={pickerId}
        value={state.selectedModelId ?? ""}
        onChange={(event) => onChange(event.target.value)}
        disabled={state.modelsStatus === "loading" || state.models.length === 0}
        className="flex-1 rounded border border-border bg-sunken px-1.5 py-1 text-xs text-ink disabled:cursor-not-allowed disabled:opacity-50"
      >
        {state.modelsStatus === "loading" && <option value="">Loading models…</option>}
        {/* Claude Code is not a model to pick here: it is the other mode, switched by `EngineSwitch`. */}
        {state.models.filter((model) => model.engine === "api").map((model) => (
          <option key={model.id} value={model.id}>
            {model.displayName} — ${model.inputRatePer1M} in / ${model.outputRatePer1M} out per 1M
          </option>
        ))}
      </select>
    </div>
  );
}

/**
 * The two modes side by side, above the box they apply to. Shown only when the catalogue offers Claude Code; in its
 * mode the picker gives way to whether the agent on the server is there to answer.
 */
export function EngineSwitch({
  state,
  onChange,
  disabled = false,
}: {
  state: AgentChatState;
  onChange: (engine: AgentEngine) => void;
  disabled?: boolean;
}) {
  const claudeCode = state.models.find((model) => model.engine === "claude_code");
  if (claudeCode === undefined) return null;
  const engine = engineOf(state);
  const locked = engineLocked(state);
  const option = (value: AgentEngine, label: string) => (
    <button
      type="button"
      role="radio"
      aria-checked={engine === value}
      disabled={disabled || (locked && engine !== value)}
      onClick={() => engine !== value && onChange(value)}
      className={`flex-1 cursor-pointer rounded px-2 py-1 text-[11px] transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
        engine === value ? "bg-primary-strong text-ink-inverse" : "text-ink-secondary hover:bg-primary-soft"
      }`}
    >
      {label}
    </button>
  );
  return (
    <div className="mt-2 flex flex-col gap-1">
      <div role="radiogroup" aria-label="Agent" className="flex gap-1 rounded border border-border bg-sunken p-0.5">
        {option("api", "API")}
        {option("claude_code", "Claude Code")}
      </div>
      {locked && (
        <p className="text-[11px] text-ink-muted">This conversation stays in its mode — start a new one to switch.</p>
      )}
      {engine === "claude_code" && (
        <p role="status" className={`text-[11px] ${claudeCode.available ? "text-ink-muted" : "text-critical"}`}>
          {claudeCode.available
            ? "Claude Code on the server · connected · one session, shared with Telegram"
            : "Claude Code on the server is not connected — its session or channel is down"}
        </p>
      )}
    </div>
  );
}

export function Transcript({
  messages,
  turn,
  unclaimedToolCalls,
  emptyText = "Ask the agent about the market on screen.",
}: {
  messages: readonly ChatMessage[];
  turn: AgentChatState["turn"];
  unclaimedToolCalls: readonly AgentToolCall[];
  emptyText?: string;
}) {
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // `scrollTop`, not `scrollIntoView`: the latter is not implemented in jsdom, and the
    // container is the thing that scrolls anyway.
    const list = listRef.current;
    if (list) list.scrollTop = list.scrollHeight;
  }, [messages.length, turn]);

  return (
    <div
      ref={listRef}
      // `polite`: a reply arriving is worth announcing, never worth cutting off whatever
      // the operator is reading on the chart beside it.
      aria-live="polite"
      className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto p-3"
    >
      {messages.length === 0 && turn === null && (
        <p className="text-xs text-ink-faint">{emptyText}</p>
      )}
      {messages.map((message) => (
        // The calls come before the reply they produced, which is the order they happened
        // in — the agent read, then answered.
        <Fragment key={message.id}>
          {message.toolCalls.map((call) => (
            <ToolCallEntry key={`${message.id}-${call.roundIndex}-${call.position}`} call={call} />
          ))}
          <Bubble message={message} />
        </Fragment>
      ))}
      {unclaimedToolCalls.length > 0 && <UnclaimedCalls calls={unclaimedToolCalls} />}
          {/* Before the first fragment the panel already says something happened — a message that
              vanished into a silent screen is indistinguishable from one never sent. */}
          {/* The turn's own calls, shown as they arrive rather than at the end: a round of tools produces
              no text, and without them the panel says "thinking…" through the busiest part of the turn. */}
      {(turn?.status === "waiting" || turn?.status === "streaming") &&
        turn.toolCalls.map((call) => (
          <ToolCallEntry key={`turn-${call.roundIndex}-${call.position}`} call={call} />
        ))}
      {turn?.status === "waiting" && <ThinkingBubble />}
      {turn?.status === "streaming" && (
        <Bubble
          message={{
            id: "turn",
            role: "agent",
            text: turn.text,
            incomplete: false,
            stopped: false,
            toolCalls: [],
          }}
          streaming
        />
      )}
      {turn?.status === "unreachable" && (
        // Not a bubble: no agent reply happened, so nothing here impersonates one.
        <p className="rounded border border-critical/40 bg-critical/10 px-3 py-2 text-xs text-critical">
          the agent module is not reachable — {turn.message}
        </p>
      )}
    </div>
  );
}

/**
 * Calls the module kept that no reply claimed — a turn that died with something in flight, so they belong to no
 * exchange and sit under a heading at the end. One of these can be an order no sentence anywhere mentions.
 */
function UnclaimedCalls({ calls }: { calls: readonly AgentToolCall[] }) {
  return (
    <div className="flex flex-col gap-2 rounded border border-critical/40 bg-critical/5 p-2">
      <p className="text-[11px] text-critical">
        {calls.length === 1 ? "One call was" : `${calls.length} calls were`} left without a
        reply — the agent sent {calls.length === 1 ? "it" : "them"} and the turn ended before an
        answer was recorded. Check the account before asking again.
      </p>
      {calls.map((call) => (
        <ToolCallEntry
          key={`unclaimed-${call.roundIndex}-${call.position}-${call.name}`}
          call={call}
        />
      ))}
    </div>
  );
}

function ThinkingBubble() {
  return (
    <div className="flex justify-start">
      <div className="rounded-lg rounded-bl-sm border border-border bg-panel-strong px-3 py-2 text-xs text-ink-faint">
        thinking…
      </div>
    </div>
  );
}

function Bubble({ message, streaming = false }: { message: ChatMessage; streaming?: boolean }) {
  const operator = message.role === "operator";
  return (
    <div className={`flex ${operator ? "justify-end" : "justify-start"}`}>
      <div
        // Whose turn it is carries on shape and side as well as tint: the two bubbles differ
        // by alignment and by border, so they stay apart where the tint does not survive.
        className={`max-w-[85%] rounded-lg px-3 py-2 text-xs leading-relaxed wrap-break-word ${
          operator
            ? "rounded-br-sm bg-primary-soft text-ink"
            : message.incomplete && !message.stopped
              ? "rounded-bl-sm border border-critical/50 bg-panel-strong text-ink-secondary"
              : "rounded-bl-sm border border-border bg-panel-strong text-ink-secondary"
        }`}
      >
            {/* The operator's own words stay literal — they typed them, so reinterpreting `*` as emphasis
                would be this panel putting words in their mouth. */}
        {operator ? message.text : <MessageBody text={message.text} streaming={streaming} />}
            {/* Never shown as a whole reply — the module's own `incomplete` flag, carried straight through. */}
        {!operator && message.incomplete && (
          message.stopped ? (
              // Not critical-coloured and not called a break: nothing went wrong here, the operator
              // ended it.
            <div className="mt-1 text-[10px] font-semibold text-ink-faint">■ stopped by you</div>
          ) : (
            <div className="mt-1 text-[10px] font-semibold text-critical">⚠ incomplete — broke off</div>
          )
        )}
      </div>
    </div>
  );
}

export function Composer({
  onSend,
  onStop,
  onTranscribe,
  disabled,
  placeholder = "Ask the agent…",
  children,
}: {
  onSend: (text: string) => void;
  /** Ends the turn in flight. Takes the place of Send while one is running — the button the operator is
   *  looking at is the one they can use, and there is nothing else in this corner to reach for. */
  onStop: () => void;
  /** Turns a voice message into text, which then goes through `onSend`. Absent, or a browser that cannot record,
   *  and there is no microphone. */
  onTranscribe?: (audio: Blob, signal: AbortSignal) => Promise<string>;
  disabled: boolean;
  placeholder?: string;
  /** Rendered between the box and the send row — the model picker, today. */
  children?: ReactNode;
}) {
  const [draft, setDraft] = useState("");
  const voice = useVoiceMessage(onTranscribe, onSend);

  function submit(): void {
    if (disabled) return;
    onSend(draft);
    setDraft("");
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>): void {
    // Enter sends, Shift+Enter breaks the line: a chat box, not a form field. An operator
    // types far more one-line questions than paragraphs.
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  }

  const button =
    "cursor-pointer rounded border px-2 py-1 text-xs transition-colors disabled:cursor-not-allowed disabled:border-border disabled:bg-transparent disabled:text-ink-faint";
  const sendButton = `${button} ml-auto border-primary-line bg-primary-soft text-ink hover:bg-primary-strong hover:text-ink-inverse`;

  return (
    <div className="shrink-0 border-t border-primary-line bg-panel-strong p-3">
      {voice.phase === "recording" || voice.phase === "transcribing" ? (
        <div
          role="status"
          aria-label={voice.phase === "recording" ? "Recording a voice message" : "Transcribing"}
          className="flex h-[52px] items-center gap-2 rounded border border-primary-line bg-sunken px-2 text-xs text-ink"
        >
          {voice.phase === "recording" ? (
            <>
              <span aria-hidden className="h-2 w-2 animate-pulse rounded-full bg-critical" />
              <span className="tabular-nums">{clock(voice.seconds)}</span>
              <span className="text-ink-faint">/ {clock(MAX_RECORDING_SECONDS)}</span>
            </>
          ) : (
            <span className="text-ink-secondary">Transcribing…</span>
          )}
        </div>
      ) : (
        <textarea
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onKeyDown}
          rows={2}
          disabled={disabled}
          aria-label="Message the agent"
          placeholder={disabled ? "Waiting for the reply…" : placeholder}
          className="w-full resize-none rounded border border-primary-line bg-sunken px-2 py-1.5 text-xs text-ink placeholder:text-ink-faint focus:border-primary focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
        />
      )}
      {voice.error !== null && (
        <p role="alert" className="mt-1 text-[11px] text-critical">
          {voice.error}
        </p>
      )}
      {children}
      <div className="mt-2 flex items-center gap-2">
        {voice.phase === "recording" ? (
          <>
            <button type="button" onClick={voice.cancel} className={`${button} border-border text-ink-secondary hover:text-ink`}>
              Cancel
            </button>
            <button type="button" onClick={voice.finish} className={sendButton}>
              Send
            </button>
          </>
        ) : (
          <>
            <span className="text-[10px] text-ink-faint">Enter sends · Shift+Enter new line</span>
            {disabled ? (
              <button
                type="button"
                onClick={onStop}
                className="ml-auto cursor-pointer rounded border border-critical/40 px-2 py-1 text-xs text-critical transition-colors hover:bg-critical hover:text-ink-inverse"
              >
                Stop
              </button>
            ) : (
              <>
                {voice.available && (
                  <button
                    type="button"
                    onClick={voice.start}
                    disabled={voice.phase === "transcribing"}
                    aria-label="Record a voice message"
                    title="Record a voice message — it is sent as text"
                    className={`${button} ml-auto border-primary-line text-ink hover:bg-primary-soft`}
                  >
                    🎙
                  </button>
                )}
                <button
                  type="button"
                  onClick={submit}
                  disabled={draft.trim() === "" || voice.phase === "transcribing"}
                  className={voice.available ? sendButton.replace(" ml-auto", "") : sendButton}
                >
                  Send
                </button>
              </>
            )}
          </>
        )}
      </div>
    </div>
  );
}

function clock(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

type VoicePhase = "idle" | "starting" | "recording" | "transcribing";

/** Record → stop → text → `onSend`. The blob lives in this closure until the transcription answers. */
function useVoiceMessage(
  transcribe: ((audio: Blob, signal: AbortSignal) => Promise<string>) | undefined,
  onSend: (text: string) => void,
) {
  const [phase, setPhase] = useState<VoicePhase>("idle");
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const recording = useRef<Recording | null>(null);
  const aborter = useRef<AbortController | null>(null);
  // In refs, not in the effect's dependencies: the parent hands a new `onSend` on every render, and the clock must not
  // start again each time it does.
  const startedAt = useRef(0);
  const latest = useRef({ transcribe, onSend });
  latest.current = { transcribe, onSend };

  const finish = useRef(async () => {
    const current = recording.current;
    const { transcribe: toText } = latest.current;
    if (current === null || toText === undefined) return;
    recording.current = null;
    setPhase("transcribing");
    const controller = new AbortController();
    aborter.current = controller;
    try {
      const audio = await current.stop();
      const text = await toText(audio, controller.signal);
      if (!controller.signal.aborted) latest.current.onSend(text);
    } catch (cause) {
      if (!controller.signal.aborted) setError(`The voice message was not sent: ${(cause as Error).message}`);
    } finally {
      if (!controller.signal.aborted) setPhase("idle");
    }
  }).current;

  useEffect(() => {
    if (phase !== "recording") return;
    const tick = window.setInterval(() => {
      const elapsed = Math.floor((Date.now() - startedAt.current) / 1000);
      setSeconds(elapsed);
      if (elapsed >= MAX_RECORDING_SECONDS) void finish();
    }, 250);
    return () => window.clearInterval(tick);
  }, [phase, finish]);

  useEffect(
    () => () => {
      recording.current?.cancel();
      aborter.current?.abort();
    },
    [],
  );

  return {
    available: transcribe !== undefined && canRecord(),
    phase,
    seconds,
    error,
    async start() {
      setError(null);
      setSeconds(0);
      setPhase("starting");
      try {
        recording.current = await startRecording();
        startedAt.current = Date.now();
        setPhase("recording");
      } catch (cause) {
        setError((cause as Error).message);
        setPhase("idle");
      }
    },
    finish: () => void finish(),
    cancel() {
      recording.current?.cancel();
      recording.current = null;
      setPhase("idle");
    },
  };
}
