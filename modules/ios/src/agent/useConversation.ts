// A new conversation is created on its first message only (one made every time the tab opens is a list of empty rows). A
// turn the phone loses — background, dropped connection, the operator leaving it — keeps running on the workbench.
import { useCallback, useEffect, useRef, useState } from "react";
import { AppState } from "react-native";
import type { AgentApi, AgentEngine, AgentMessage, AgentModel, AgentSession } from "./api.ts";
import type { AgentToolCall } from "./toolCall.ts";

/** The reply as it is arriving. It is not an `AgentMessage`: it has no id and is not in the transcript yet. */
export interface Streaming {
  text: string;
  toolCalls: AgentToolCall[];
}

export interface Conversation {
  messages: AgentMessage[];
  streaming: Streaming | null;
  /** The turn is running on the workbench and the phone is reading its transcript instead of its stream. */
  catchingUp: boolean;
  models: AgentModel[];
  modelId: string | null;
  sessions: AgentSession[];
  sessionId: number | null;
  loading: boolean;
  error: string | null;
  send(content: string): void;
  stop(): void;
  open(sessionId: number): void;
  startNew(): void;
  /** Reads the list of conversations again. */
  refresh(): void;
  chooseModel(modelId: string): void;
  /** Which agent the conversation is held with, read off the model it is on. */
  engine: AgentEngine;
  /** A conversation that exists keeps its engine: the two agents do not share what was said. Only a new one chooses. */
  engineLocked: boolean;
  /** Chooses the engine of the new conversation; a no-op once it exists. Back to the API it is the model picked before. */
  chooseEngine(engine: AgentEngine): void;
  dismissError(): void;
}

export const CATCH_UP_EVERY_MS = 3_000;
export const CATCH_UP_TRIES = 40;

const messageOf = (cause: unknown): string => (cause instanceof Error ? cause.message : "nie można połączyć się z workbenchem");
const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

export function useConversation(api: AgentApi, pause: (ms: number) => Promise<void> = wait): Conversation {
  const [messages, setMessages] = useState<AgentMessage[]>([]);
  const [streaming, setStreaming] = useState<Streaming | null>(null);
  const [catchingUp, setCatchingUp] = useState(false);
  const [models, setModels] = useState<AgentModel[]>([]);
  const [sessions, setSessions] = useState<AgentSession[]>([]);
  const [modelId, setModelId] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const turn = useRef<AbortController | null>(null);
  const reading = useRef<AbortController | null>(null);
  const opening = useRef<AbortController | null>(null);
  const current = useRef<number | null>(null);

  const remember = useCallback((id: number | null) => {
    current.current = id;
    setSessionId(id);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void (async () => {
      try {
        const [catalogue, list] = await Promise.all([api.listModels(controller.signal), api.listSessions(controller.signal)]);
        if (controller.signal.aborted) return;
        setModels(catalogue);
        setSessions(list);
        setModelId(list[0]?.currentModelId ?? null);
        setLoading(false);
      } catch (cause) {
        if (controller.signal.aborted) return;
        setError(messageOf(cause));
        setLoading(false);
      }
    })();
    return () => controller.abort();
  }, [api]);

  /** Another conversation on screen: the phone stops reading the running turn (it goes on, on the workbench) and any earlier read. */
  const leave = useCallback(() => {
    turn.current?.abort();
    turn.current = null;
    opening.current?.abort();
    opening.current = null;
    setStreaming(null);
    setCatchingUp(false);
  }, []);

  const open = useCallback(
    (id: number) => {
      leave();
      remember(id);
      setMessages([]);
      setModelId(sessions.find((s) => s.id === id)?.currentModelId ?? null);
      const controller = new AbortController();
      opening.current = controller;
      void api.listMessages(id, controller.signal).then(
        (transcript) => {
          if (!controller.signal.aborted) setMessages(transcript);
        },
        (cause: unknown) => {
          if (!controller.signal.aborted) setError(messageOf(cause));
        },
      );
    },
    [api, leave, remember, sessions],
  );

  const startNew = useCallback(() => {
    leave();
    remember(null);
    setMessages([]);
    setError(null);
  }, [leave, remember]);

  const refresh = useCallback(() => {
    void api.listSessions(new AbortController().signal).then(setSessions, (cause: unknown) => setError(messageOf(cause)));
  }, [api]);

  /** The turn went on without this phone: read the transcript until the agent's reply is in it. */
  const catchUp = useCallback(
    async (id: number, signal: AbortSignal): Promise<AgentMessage[] | null> => {
      setCatchingUp(true);
      try {
        for (let attempt = 0; attempt < CATCH_UP_TRIES && !signal.aborted; attempt += 1) {
          // While the app is behind the screen lock the read waits: it would only fail and burn a try.
          while (AppState.currentState === "background" && !signal.aborted) await pause(500);
          try {
            const transcript = await api.listMessages(id, signal);
            if (transcript[transcript.length - 1]?.role === "agent") return transcript;
          } catch {
            // A read that failed is the same as one that found nothing yet.
          }
          await pause(CATCH_UP_EVERY_MS);
        }
        return null;
      } finally {
        if (!signal.aborted) setCatchingUp(false);
      }
    },
    [api, pause],
  );

  const send = useCallback(
    (content: string) => {
      if (turn.current !== null) return;
      const controller = new AbortController();
      turn.current = controller;
      setError(null);

      // Every write below is the turn's own: once the operator left it (`leave`), its session is no longer the one on screen.
      const mine = () => !controller.signal.aborted;
      void (async () => {
        try {
          if (current.current === null) {
            const session = await api.createSession(modelId, controller.signal);
            if (!mine()) return;
            remember(session.id);
            setModelId(session.currentModelId);
          }
          const id = current.current as number;
          // Shown before the workbench confirms it: it stores the message before the model is ever called.
          setMessages((previous) => [...previous, { id: -Date.now(), role: "operator", content, incomplete: false, stopped: false, createdAt: new Date(), toolCalls: [] }]);
          setStreaming({ text: "", toolCalls: [] });

          const reader = new AbortController();
          reading.current = reader;
          const stop = () => reader.abort();
          controller.signal.addEventListener("abort", stop);
          let finished = false;
          try {
            const events = await api.sendMessage(id, content, reader.signal);
            for await (const event of events) {
              if (!mine()) break;
              if (event.kind === "fragment") setStreaming((p) => ({ text: (p?.text ?? "") + event.text, toolCalls: p?.toolCalls ?? [] }));
              else if (event.kind === "toolCall") setStreaming((p) => ({ text: p?.text ?? "", toolCalls: [...(p?.toolCalls ?? []), event.call] }));
              else if (event.kind === "error") setError(event.message);
              else finished = true;
            }
          } catch (cause) {
            // The operator leaving (abort of the whole turn) is not a lost connection; anything else is.
            if (controller.signal.aborted) throw cause;
          } finally {
            controller.signal.removeEventListener("abort", stop);
            if (reading.current === reader) reading.current = null;
          }

          let transcript: AgentMessage[] | null;
          if (finished) transcript = await api.listMessages(id, controller.signal);
          else {
            setStreaming((p) => p);
            transcript = await catchUp(id, controller.signal);
            if (!mine()) return;
            if (transcript === null) {
              setError("Odpowiedź nie dotarła — sprawdź rozmowę za chwilę");
              transcript = await api.listMessages(id, controller.signal).catch(() => null);
            }
          }
          if (!mine()) return;
          if (transcript !== null) setMessages(transcript);
          setSessions(await api.listSessions(controller.signal));
        } catch (cause) {
          if (mine()) setError(messageOf(cause));
        } finally {
          if (turn.current === controller) {
            setStreaming(null);
            turn.current = null;
          }
        }
      })();
    },
    [api, modelId, remember, catchUp],
  );

  // Back from the background mid-turn: the stream the system suspended is not trusted; the transcript is read instead.
  useEffect(() => {
    const subscription = AppState.addEventListener("change", (state) => {
      if (state === "active" && turn.current !== null) reading.current?.abort();
    });
    return () => subscription.remove();
  }, []);

  const stop = useCallback(() => {
    const id = current.current;
    if (id === null || turn.current === null) return;
    // The workbench's stop, not the abort: aborting the request would leave the turn running with nobody reading it.
    void api.stop(id, new AbortController().signal).catch((cause: unknown) => setError(messageOf(cause)));
  }, [api]);

  const chooseModel = useCallback(
    (next: string) => {
      setModelId(next);
      const id = current.current;
      if (id === null) return;
      void api.setModel(id, next, new AbortController().signal).catch((cause: unknown) => setError(messageOf(cause)));
    },
    [api],
  );

  const lastApiModel = useRef<string | null>(null);
  const engine: AgentEngine = models.find((m) => m.id === modelId)?.engine ?? "api";

  const chooseEngine = useCallback(
    (next: AgentEngine) => {
      if (current.current !== null) return;
      const picked = models.find((m) => m.id === modelId);
      if (picked?.engine === "api") lastApiModel.current = picked.id;
      const target =
        next === "claude_code"
          ? models.find((m) => m.engine === "claude_code")
          : (models.find((m) => m.id === lastApiModel.current) ?? models.find((m) => m.engine === "api"));
      if (target !== undefined && target.id !== modelId) chooseModel(target.id);
      // Whether Claude Code is connected is the one fact in the catalogue that changes.
      void api.listModels(new AbortController().signal).then(setModels, () => undefined);
    },
    [api, models, modelId, chooseModel],
  );

  useEffect(() => {
    return () => {
      turn.current?.abort();
      opening.current?.abort();
    };
  }, []);

  return { messages, streaming, catchingUp, models, modelId, sessions, sessionId, loading, error, send, stop, open, startNew, refresh, chooseModel, engine, engineLocked: sessionId !== null, chooseEngine, dismissError: () => setError(null) };
}
