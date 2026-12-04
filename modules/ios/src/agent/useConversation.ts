// The conversations, resumed rather than started: the newest is picked up on open, and a new one is created on its first
// message only (a session made every time the tab opens is a list of empty rows). A turn the phone loses — the app went to
// the background, the connection dropped — keeps running on the workbench, so the reply is read back from the transcript.
import { useCallback, useEffect, useRef, useState } from "react";
import { AppState } from "react-native";
import type { AgentApi, AgentMessage, AgentModel, AgentSession } from "./api.ts";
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
  chooseModel(modelId: string): void;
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
  const current = useRef<number | null>(null);
  const unmounted = useRef(false);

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
        const newest = list[0];
        if (newest !== undefined) {
          remember(newest.id);
          setModelId(newest.currentModelId);
          setMessages(await api.listMessages(newest.id, controller.signal));
        }
        setLoading(false);
      } catch (cause) {
        if (controller.signal.aborted) return;
        setError(messageOf(cause));
        setLoading(false);
      }
    })();
    return () => controller.abort();
  }, [api, remember]);

  const open = useCallback(
    (id: number) => {
      if (id === current.current) return;
      remember(id);
      setMessages([]);
      setStreaming(null);
      setModelId(sessions.find((s) => s.id === id)?.currentModelId ?? null);
      void api.listMessages(id, new AbortController().signal).then(setMessages, (cause: unknown) => setError(messageOf(cause)));
    },
    [api, remember, sessions],
  );

  const startNew = useCallback(() => {
    remember(null);
    setMessages([]);
    setStreaming(null);
    setError(null);
  }, [remember]);

  /** The turn went on without this phone: read the transcript until the agent's reply is in it. */
  const catchUp = useCallback(
    async (id: number): Promise<AgentMessage[] | null> => {
      setCatchingUp(true);
      try {
        for (let attempt = 0; attempt < CATCH_UP_TRIES && !unmounted.current; attempt += 1) {
          // While the app is behind the screen lock the read waits: it would only fail and burn a try.
          while (AppState.currentState === "background" && !unmounted.current) await pause(500);
          try {
            const transcript = await api.listMessages(id, new AbortController().signal);
            if (transcript[transcript.length - 1]?.role === "agent") return transcript;
          } catch {
            // A read that failed is the same as one that found nothing yet.
          }
          await pause(CATCH_UP_EVERY_MS);
        }
        return null;
      } finally {
        setCatchingUp(false);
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

      void (async () => {
        let id: number | null = null;
        try {
          if (current.current === null) {
            const session = await api.createSession(modelId, controller.signal);
            remember(session.id);
            setModelId(session.currentModelId);
          }
          id = current.current as number;
          // Shown before the workbench confirms it: it stores the message before the model is ever called.
          setMessages((previous) => [...previous, { id: -Date.now(), role: "operator", content, incomplete: false, stopped: false, createdAt: new Date(), toolCalls: [] }]);
          setStreaming({ text: "", toolCalls: [] });

          reading.current = new AbortController();
          const stop = () => reading.current?.abort();
          controller.signal.addEventListener("abort", stop);
          let finished = false;
          try {
            const events = await api.sendMessage(id, content, reading.current.signal);
            for await (const event of events) {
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
            reading.current = null;
          }

          let transcript: AgentMessage[] | null;
          if (finished) transcript = await api.listMessages(id, controller.signal);
          else {
            setStreaming((p) => p);
            transcript = await catchUp(id);
            if (transcript === null) {
              setError("Odpowiedź nie dotarła — sprawdź rozmowę za chwilę");
              transcript = await api.listMessages(id, controller.signal).catch(() => null);
            }
          }
          if (transcript !== null) setMessages(transcript);
          setSessions(await api.listSessions(controller.signal));
        } catch (cause) {
          if (!controller.signal.aborted) setError(messageOf(cause));
        } finally {
          setStreaming(null);
          turn.current = null;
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

  useEffect(() => {
    unmounted.current = false;
    return () => {
      unmounted.current = true;
      turn.current?.abort();
    };
  }, []);

  return { messages, streaming, catchingUp, models, modelId, sessions, sessionId, loading, error, send, stop, open, startNew, chooseModel, dismissError: () => setError(null) };
}
