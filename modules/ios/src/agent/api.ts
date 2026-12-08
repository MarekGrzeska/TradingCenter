// The conversation as the phone talks to it: the same routes as the terminal and pocket (`/...`), the turn read as it
// arrives. A refusal (402 the cost limit, 409, 422) reaches the screen with the module's own words.
import type { Http } from "../api/http.ts";
import type { components } from "../data/contract.agent.generated.ts";
import { recordingPart } from "./voice.ts";
import { readAgentStream, type AgentStreamEvent } from "./stream.ts";
import { mapToolCall, type AgentToolCall } from "./toolCall.ts";

export type { AgentStreamEvent } from "./stream.ts";
export type { AgentToolCall } from "./toolCall.ts";

type Wire = components["schemas"];

/** Who answers: a model of the API the workbench pays for, or Claude Code on the server, on the subscription. */
export type AgentEngine = "api" | "claude_code";

export interface AgentModel {
  id: string;
  displayName: string;
  costRank: number;
  engine: AgentEngine;
  /** For Claude Code, whether its channel on the server asked for messages lately; always true for the API. */
  available: boolean;
}

export interface AgentSession {
  id: number;
  title: string | null;
  currentModelId: string;
  /** The engine the conversation was started on; the workbench refuses a change to the other one. */
  engine: AgentEngine;
  lastActiveAt: Date;
}

export interface AgentMessage {
  id: number;
  role: "operator" | "agent";
  content: string;
  /** The turn ended without finishing; `stopped` says the operator ended it — "it broke" is not "I stopped it". */
  incomplete: boolean;
  stopped: boolean;
  createdAt: Date;
  toolCalls: AgentToolCall[];
}

// Read with a fallback: an app installed ahead of the workbench sees a catalogue without either field.
export const mapModel = (raw: Wire["ModelOut"]): AgentModel => ({
  id: raw.id,
  displayName: raw.display_name,
  costRank: raw.cost_rank,
  engine: raw.engine === "claude_code" ? "claude_code" : "api",
  available: raw.available ?? true,
});

export const mapSession = (raw: Wire["SessionOut"]): AgentSession => ({
  id: raw.id,
  title: raw.title,
  currentModelId: raw.current_model_id,
  engine: raw.engine === "claude_code" ? "claude_code" : "api",
  lastActiveAt: new Date(raw.last_active_at),
});

export const mapMessage = (raw: Wire["MessageOut"]): AgentMessage => ({
  id: raw.id,
  role: raw.role === "operator" ? "operator" : "agent",
  content: raw.content,
  incomplete: raw.incomplete,
  stopped: raw.stopped ?? false,
  createdAt: new Date(raw.created_at),
  toolCalls: (raw.tool_calls ?? []).map((c) => mapToolCall(c as never)),
});

export interface AgentApi {
  listModels(signal: AbortSignal): Promise<AgentModel[]>;
  listSessions(signal: AbortSignal): Promise<AgentSession[]>;
  createSession(modelId: string | null, signal: AbortSignal): Promise<AgentSession>;
  setModel(sessionId: number, modelId: string, signal: AbortSignal): Promise<AgentSession>;
  listMessages(sessionId: number, signal: AbortSignal): Promise<AgentMessage[]>;
  /** The turn as it happens. The operator's own message is stored before the first fragment arrives. */
  sendMessage(sessionId: number, content: string, signal: AbortSignal): Promise<AsyncGenerator<AgentStreamEvent>>;
  /** Ends the running turn; what was said stays, marked stopped. */
  stop(sessionId: number, signal: AbortSignal): Promise<void>;
  /** What a voice message said; the workbench keeps nothing of the recording. */
  transcribe(uri: string, signal: AbortSignal): Promise<string>;
}

export function createAgentApi(http: Http): AgentApi {
  return {
    async listModels(signal) {
      return (await http.json<Wire["ModelOut"][]>("/models", { signal })).map(mapModel);
    },
    async listSessions(signal) {
      return (await http.json<Wire["SessionOut"][]>("/sessions", { signal })).map(mapSession);
    },
    async createSession(modelId, signal) {
      return mapSession(await http.json<Wire["SessionOut"]>("/sessions", { method: "POST", body: modelId === null ? {} : { model_id: modelId }, signal }));
    },
    async setModel(sessionId, modelId, signal) {
      return mapSession(await http.json<Wire["SessionOut"]>(`/sessions/${sessionId}`, { method: "PATCH", body: { model_id: modelId }, signal }));
    },
    async listMessages(sessionId, signal) {
      return (await http.json<Wire["MessageOut"][]>(`/sessions/${sessionId}/messages`, { signal })).map(mapMessage);
    },
    async sendMessage(sessionId, content, signal) {
      const response = await http.raw(`/sessions/${sessionId}/messages`, { method: "POST", body: { content }, signal });
      if (response.body === null) throw new Error("the workbench answered the turn with no body to read");
      return readAgentStream(response.body);
    },
    async stop(sessionId, signal) {
      await http.raw(`/sessions/${sessionId}/stop`, { method: "POST", signal });
    },
    async transcribe(uri, signal) {
      const form = new FormData();
      // The cast is for the DOM's type, which knows only Blobs; `expo/fetch` reads the part's `bytes()`.
      form.append("file", recordingPart(uri) as unknown as Blob);
      return (await http.json<Wire["TranscriptionOut"]>("/transcriptions", { method: "POST", body: form, signal })).text;
    },
  };
}
