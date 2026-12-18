import { noIdentity, type Identity } from "../auth/identity";
import { resolveEndpoints } from "../data/config";
import type { components } from "../data/contract.agent.generated";
import { jsonClient, statusMapper } from "../data/http";
import { workbenchIdentity } from "../data/marketData";
import { parseIsoToEpochSeconds } from "../data/time";
import { MarketDataError } from "../data/types";
import { readAgentStream, type AgentStreamEvent } from "./stream";
import { strategyInViewToWire, type AgentStrategyInView } from "./strategyInView";
import { mapToolCall, type AgentToolCall, type RawToolCall } from "./toolCall";
import { fileNameFor } from "./voiceRecorder";

export type { AgentToolCall, ToolOutcome } from "./toolCall";

/**
 * Over types generated from the conversation surface's own OpenAPI document (`contract.agent.generated.ts`), the
 * sixth contract checked in CI — until P8 this file was hand-written and the one seam `contract:check` could not
 * see. The `map*` functions stay hand-written: they turn ISO strings into epoch seconds and snake into camel.
 * Money and rates travel as strings and stay strings — this file renders them, it does not add them.
 */

type Wire = components["schemas"];

/** Who answers: a model of the API the workbench pays for, or Claude Code on the server, on the subscription. */
export type AgentEngine = "api" | "claude_code";

export interface AgentModel {
  id: string;
  displayName: string;
  costRank: number;
  inputRatePer1M: string;
  outputRatePer1M: string;
  engine: AgentEngine;
  /** Whether it can answer now: for Claude Code, whether its channel on the server asked for messages lately. */
  available: boolean;
}

export type ChatRole = "operator" | "agent";

export interface AgentSession {
  id: number;
  title: string | null;
  currentModelId: string;
  /** The engine the conversation was started on; the workbench refuses a change to the other one. */
  engine: AgentEngine;
  createdAt: number;
  lastActiveAt: number;
}

export interface AgentMessage {
  id: number;
  role: ChatRole;
  content: string;
  modelId: string | null;
  promptVersion: string | null;
  incomplete: boolean;
  /** Why it is incomplete, when the module knows: the operator stopped it. False against a module from
   *  before stopping existed, which reads as "it broke" — the only thing that could happen then. */
  stopped: boolean;
  createdAt: number;
  /** How the agent got to this reply. Empty on an operator's message, on a reply that asked nothing, and
   *  against a module from before this was on the wire — the mapper defaults rather than reads `undefined`. */
  toolCalls: AgentToolCall[];
}

export interface AgentUsageAggregate {
  key: string;
  inputTokens: number;
  outputTokens: number;
  cost: string;
  unknownCount: number;
}

export interface AgentUsageSummary {
  totalCost: string;
  byModel: AgentUsageAggregate[];
  bySession: AgentUsageAggregate[];
  byDay: AgentUsageAggregate[];
}

export interface AgentPrompt {
  version: string;
  withTools: string;
  withoutTools: string;
  updatedAt: number;
}

export interface UsageRange {
  /** Epoch seconds, inclusive — converted to the ISO instants `GET /usage`'s `from`/`to`
   *  query params expect. Absent means "no bound on this side". */
  from?: number;
  to?: number;
}

/** One indicator the agent asked the chart to draw — the terminal's own selection shape
 *  minus the instance key, which this side hands out when it applies the command. */
export interface AgentChartIndicator {
  id: string;
  params: Record<string, number>;
  color: string | null;
}

/** Which fragment of the time axis the chart should show — epoch seconds here, ISO 8601 UTC on the wire.
 *  Exactly one of the three shapes is filled: a range, a point with a span, or `lastBars` alone. */
export interface AgentChartFocus {
  from: number | null;
  to: number | null;
  around: number | null;
  bars: number | null;
  lastBars: number | null;
}

/** What the agent set the chart to, as of `sequence`. A null field means "leave it as it is": several
 *  commands arrive folded into one, and a field none of them touched is still untouched here. */
export interface AgentChartCommand {
  sequence: number;
  symbol: string | null;
  resolution: string | null;
  indicators: AgentChartIndicator[] | null;
  focus: AgentChartFocus | null;
}

/** One object standing on an instrument's chart, in the terminal's own shapes. Unlike an indicator result it is not
 *  computed from candles: it belongs to the instrument, and the chart keeps it across a resolution change. */
export type AgentDrawingGeometry =
  | { kind: "level"; price: number; at: number | null }
  | { kind: "zone"; top: number; bottom: number; from: number | null; to: number | null }
  | {
      kind: "trendline";
      a: { time: number; price: number };
      b: { time: number; price: number };
    }
  /** A stretch of time with no price; `end` null is a single moment. */
  | { kind: "span"; start: number; end: number | null };

export interface AgentChartDrawing {
  id: number;
  symbol: string;
  geometry: AgentDrawingGeometry;
  label: string | null;
  color: string | null;
  /** Markdown read whole on a click; null when the drawing carries none. */
  note: string | null;
  /** Whether the chart draws it. Hidden is not removed: the object keeps everything else it has and comes
   *  back exactly as it was. */
  hidden: boolean;
  createdAt: number;
  updatedAt: number;
}

/** What the operator may correct by hand. Every field optional and at least one required — the module's
 *  own 422 says so, this side does not check first. Only the price roles that shape has are accepted. */
export interface AgentDrawingPatch {
  price?: number;
  top?: number;
  bottom?: number;
  aPrice?: number;
  bPrice?: number;
  /** A span's moments, in epoch seconds. */
  start?: number;
  end?: number;
  label?: string;
  /** An empty string takes the note away. */
  note?: string;
  /** Hiding travels this route rather than one of its own: it is a correction of the
   *  drawing like any other, and an absent field keeps meaning "leave it". */
  hidden?: boolean;
  /** A drawing palette token, e.g. `--color-drawing-2`. */
  color?: string;
}

/** What the terminal is drawing as it asks — context for one turn, never a message. The visible span is
 *  both present or both absent: half a span is not a span, and the module reads that distinction. */
export interface AgentChartSnapshot {
  symbol: string | null;
  resolution: string;
  indicators: Array<{ id: string; params: Record<string, number>; color: string | null }>;
  visibleFrom?: number | null;
  visibleTo?: number | null;
}

export interface AgentApi {
  listModels(signal: AbortSignal): Promise<AgentModel[]>;
  listSessions(signal: AbortSignal): Promise<AgentSession[]>;
  getSession(id: number, signal: AbortSignal): Promise<AgentSession>;
  createSession(modelId: string | null, signal: AbortSignal): Promise<AgentSession>;
  setSessionModel(id: number, modelId: string, signal: AbortSignal): Promise<AgentSession>;
  renameSession(id: number, title: string, signal: AbortSignal): Promise<AgentSession>;
  /** Resolves on 204 and rejects on anything else — there is no body to map. A session
   *  already gone answers 404, indistinguishable from one that never existed. */
  deleteSession(id: number, signal: AbortSignal): Promise<void>;
  getMessages(id: number, signal: AbortSignal): Promise<AgentMessage[]>;
  /** The calls no reply ever claimed — a row here records an order whose fate nobody knows. Its own route rather
   *  than a field: a field means an object, which a terminal deployed before the module would have called `map` on. */
  getUnclaimedToolCalls(id: number, signal: AbortSignal): Promise<AgentToolCall[]>;
  /** Posts the operator's turn and hands back its reply as typed events. Rejecting here means nothing was
   *  accepted; a rejection while iterating means the turn was accepted and broke partway through. */
  sendMessage(
    id: number,
    content: string,
    signal: AbortSignal,
    chart?: AgentChartSnapshot | null,
    strategy?: AgentStrategyInView | null,
  ): Promise<AsyncGenerator<AgentStreamEvent>>;
  /** Ends the turn running in this conversation. Resolves on 204 — which is also the answer when nothing
   *  was running, because a stop landing just after the turn finished is a race. */
  stopTurn(id: number, signal: AbortSignal): Promise<void>;
  /** What the agent set the chart to since `after`, or null when it set nothing. Safe to repeat: the
   *  module keeps no cursor of its own, so asking twice answers twice the same. */
  chartCommand(after: number, signal: AbortSignal): Promise<AgentChartCommand | null>;
  /** Everything drawn on this instrument, read whole. No cursor and nothing folded: a drawing is the
   *  instrument's state, not a log to catch up with. */
  listDrawings(symbol: string, signal: AbortSignal): Promise<AgentChartDrawing[]>;
  /** Rejects with a `"refused"` `MarketDataError` on a price role this shape does not
   *  have, or a zone whose band would end up inverted — the module's own 422. */
  patchDrawing(
    id: number,
    patch: AgentDrawingPatch,
    signal: AbortSignal,
  ): Promise<AgentChartDrawing>;
  /** Resolves on 204. A drawing already gone answers 404 — an error rather than a quiet success, which is
   *  what lets the list say the removal did not happen. */
  deleteDrawing(id: number, signal: AbortSignal): Promise<void>;
  usage(range: UsageRange, signal: AbortSignal): Promise<AgentUsageSummary>;
  getPrompt(signal: AbortSignal): Promise<AgentPrompt>;
  /** Rejects with a `"refused"` `MarketDataError` on a blank variant — the module's own
   *  422, not a check this file makes first. */
  updatePrompt(withTools: string, withoutTools: string, signal: AbortSignal): Promise<AgentPrompt>;
  /** What a voice message said. The recording is not kept anywhere; the text is sent like a typed one. */
  transcribe(audio: Blob, signal: AbortSignal): Promise<string>;
}

type RawModel = Wire["ModelOut"];
type RawTranscription = Wire["TranscriptionOut"];
type RawSession = Wire["SessionOut"];
// `stopped` and `tool_calls` are required on the wire and still read with a fallback below: a terminal
// deployed ahead of the module reads a transcript without them, and the panel must open rather than throw.
type RawMessage = Wire["MessageOut"];
type RawChartFocus = Wire["ChartFocusOut"];
type RawChartCommand = Wire["ChartCommandOut"];

function mapChartFocus(raw: RawChartFocus): AgentChartFocus {
  return {
    from: raw.from === null ? null : parseIsoToEpochSeconds(raw.from),
    to: raw.to === null ? null : parseIsoToEpochSeconds(raw.to),
    around: raw.around === null ? null : parseIsoToEpochSeconds(raw.around),
    bars: raw.bars,
    lastBars: raw.last_bars,
  };
}

interface WireChartSnapshot {
  symbol: string | null;
  resolution: string;
  indicators: Array<{ id: string; params: Record<string, number>; color: string | null }>;
  visible_from?: string;
  visible_to?: string;
}

/** The one place `AgentChartSnapshot` meets the wire. The visible span is the field that does not spell the
 *  same both ways, and it travels only when both halves are known — an invented instant would be a kadr
 *  the module was never shown. */
function chartSnapshotToWire(snapshot: AgentChartSnapshot): WireChartSnapshot {
  const wire: WireChartSnapshot = {
    symbol: snapshot.symbol,
    resolution: snapshot.resolution,
    indicators: snapshot.indicators,
  };
  if (snapshot.visibleFrom != null && snapshot.visibleTo != null) {
    wire.visible_from = new Date(snapshot.visibleFrom * 1000).toISOString();
    wire.visible_to = new Date(snapshot.visibleTo * 1000).toISOString();
  }
  return wire;
}

function mapChartCommand(raw: RawChartCommand): AgentChartCommand {
  return {
    sequence: raw.sequence,
    symbol: raw.symbol,
    resolution: raw.resolution,
    indicators:
      raw.indicators === null
        ? null
        : raw.indicators.map((indicator) => ({
            id: indicator.id,
            params: indicator.params,
            color: indicator.color,
          })),
    focus: raw.focus === null ? null : mapChartFocus(raw.focus),
  };
}

type RawDrawing = Wire["ChartDrawingOut"];

function mapDrawingGeometry(raw: RawDrawing["geometry"]): AgentDrawingGeometry | null {
  // A `kind` this terminal has no shape for is skipped, not thrown on: a module deployed ahead of the
  // terminal may publish a fourth shape, and one unknown object must not take the whole read down. The
  // `string` widening is that case written into the type — the generated union knows only four.
  const kind: string = raw.kind;
  if (kind === "level" && raw.kind === "level") {
    return {
      kind: "level",
      price: raw.price,
      at: raw.at == null ? null : parseIsoToEpochSeconds(raw.at),
    };
  }
  if (kind === "zone" && raw.kind === "zone") {
    return {
      kind: "zone",
      top: raw.top,
      bottom: raw.bottom,
      from: raw.from == null ? null : parseIsoToEpochSeconds(raw.from),
      to: raw.to == null ? null : parseIsoToEpochSeconds(raw.to),
    };
  }
  if (kind === "trendline" && raw.kind === "trendline") {
    return {
      kind: "trendline",
      a: { time: parseIsoToEpochSeconds(raw.a.time), price: raw.a.price },
      b: { time: parseIsoToEpochSeconds(raw.b.time), price: raw.b.price },
    };
  }
  if (kind === "span" && raw.kind === "span") {
    return {
      kind: "span",
      start: parseIsoToEpochSeconds(raw.start),
      end: raw.end == null ? null : parseIsoToEpochSeconds(raw.end),
    };
  }
  return null;
}

function mapDrawing(raw: RawDrawing): AgentChartDrawing | null {
  const geometry = mapDrawingGeometry(raw.geometry);
  if (geometry === null) return null;
  return {
    id: raw.id,
    symbol: raw.symbol,
    geometry,
    label: raw.label,
    color: raw.color,
    note: raw.note ?? null,
    // An absent field reads as lit, never as an object to leave off the chart: a terminal deployed ahead
    // of the module would otherwise draw an empty instrument for the length of one deploy.
    hidden: raw.hidden ?? false,
    createdAt: parseIsoToEpochSeconds(raw.created_at),
    updatedAt: parseIsoToEpochSeconds(raw.updated_at),
  };
}

function drawingPatchToWire(
  patch: AgentDrawingPatch,
): Record<string, number | string | boolean> {
  const wire: Record<string, number | string | boolean> = {};
  if (patch.price !== undefined) wire.price = patch.price;
  if (patch.top !== undefined) wire.top = patch.top;
  if (patch.bottom !== undefined) wire.bottom = patch.bottom;
  if (patch.aPrice !== undefined) wire.a_price = patch.aPrice;
  if (patch.bPrice !== undefined) wire.b_price = patch.bPrice;
  if (patch.start !== undefined) wire.start = new Date(patch.start * 1000).toISOString();
  if (patch.end !== undefined) wire.end = new Date(patch.end * 1000).toISOString();
  if (patch.label !== undefined) wire.label = patch.label;
  if (patch.note !== undefined) wire.note = patch.note;
  if (patch.hidden !== undefined) wire.hidden = patch.hidden;
  if (patch.color !== undefined) wire.color = patch.color;
  return wire;
}

type RawUsageAggregate = Wire["UsageAggregateOut"];
type RawUsageSummary = Wire["UsageSummaryOut"];
type RawPrompt = Wire["PromptOut"];

function mapModel(raw: RawModel): AgentModel {
  return {
    id: raw.id,
    displayName: raw.display_name,
    costRank: raw.cost_rank,
    inputRatePer1M: raw.input_rate_per_1m,
    outputRatePer1M: raw.output_rate_per_1m,
    // Read with a fallback: a terminal deployed ahead of the workbench sees a catalogue without either field.
    engine: raw.engine === "claude_code" ? "claude_code" : "api",
    available: raw.available ?? true,
  };
}

function mapSession(raw: RawSession): AgentSession {
  return {
    id: raw.id,
    title: raw.title,
    currentModelId: raw.current_model_id,
    engine: raw.engine === "claude_code" ? "claude_code" : "api",
    createdAt: parseIsoToEpochSeconds(raw.created_at),
    lastActiveAt: parseIsoToEpochSeconds(raw.last_active_at),
  };
}

function mapMessage(raw: RawMessage): AgentMessage {
  return {
    id: raw.id,
    role: raw.role === "operator" ? "operator" : "agent",
    content: raw.content,
    modelId: raw.model_id,
    promptVersion: raw.prompt_version,
    incomplete: raw.incomplete,
    stopped: raw.stopped ?? false,
    createdAt: parseIsoToEpochSeconds(raw.created_at),
    toolCalls: (raw.tool_calls ?? []).map(mapToolCall),
  };
}

function mapUsageAggregate(raw: RawUsageAggregate): AgentUsageAggregate {
  return {
    key: raw.key,
    inputTokens: raw.input_tokens,
    outputTokens: raw.output_tokens,
    cost: raw.cost,
    unknownCount: raw.unknown_count,
  };
}

function mapUsageSummary(raw: RawUsageSummary): AgentUsageSummary {
  return {
    totalCost: raw.total_cost,
    byModel: raw.by_model.map(mapUsageAggregate),
    bySession: raw.by_session.map(mapUsageAggregate),
    byDay: raw.by_day.map(mapUsageAggregate),
  };
}

function mapPrompt(raw: RawPrompt): AgentPrompt {
  return {
    version: raw.version,
    withTools: raw.with_tools,
    withoutTools: raw.without_tools,
    updatedAt: parseIsoToEpochSeconds(raw.updated_at),
  };
}

// 422: a model id the catalogue does not know, or a patch with none at all — the module understood the
// request and declined it, the same as a resolution the archive will not take.
// 413 and 503 come from the transcription route: a recording past its ceiling, and OpenAI not answering it.
const mapStatus = statusMapper({ 404: "not-found", 413: "refused", 422: "refused", 503: "upstream" });

export function createAgentApi(httpBase: string, identity: Identity = noIdentity): AgentApi {
  const http = jsonClient("agent", mapStatus, identity);

  return {
    async listModels(signal) {
      const raw = await http.json<RawModel[]>(`${httpBase}/models`, { signal });
      return raw.map(mapModel);
    },

    async listSessions(signal) {
      const raw = await http.json<RawSession[]>(`${httpBase}/sessions`, { signal });
      return raw.map(mapSession);
    },

    async getSession(id, signal) {
      const raw = await http.json<RawSession>(`${httpBase}/sessions/${id}`, { signal });
      return mapSession(raw);
    },

    async createSession(modelId, signal) {
      const raw = await http.json<RawSession>(`${httpBase}/sessions`, {
        method: "POST",
        body: { model_id: modelId },
        signal,
      });
      return mapSession(raw);
    },

    async setSessionModel(id, modelId, signal) {
      const raw = await http.json<RawSession>(`${httpBase}/sessions/${id}`, {
        method: "PATCH",
        body: { model_id: modelId },
        signal,
      });
      return mapSession(raw);
    },

    async renameSession(id, title, signal) {
      const raw = await http.json<RawSession>(`${httpBase}/sessions/${id}`, {
        method: "PATCH",
        body: { title },
        signal,
      });
      return mapSession(raw);
    },

    async deleteSession(id, signal) {
      await http.send(`${httpBase}/sessions/${id}`, { method: "DELETE", signal });
    },

    async getMessages(id, signal) {
      const raw = await http.json<RawMessage[]>(`${httpBase}/sessions/${id}/messages`, { signal });
      return raw.map(mapMessage);
    },

    async getUnclaimedToolCalls(id, signal) {
      const raw = await http.json<RawToolCall[]>(
        `${httpBase}/sessions/${id}/unclaimed-tool-calls`,
        { signal },
      );
      return raw.map(mapToolCall);
    },

    async sendMessage(id, content, signal, chart = null, strategy = null) {
      const response = await http.send(`${httpBase}/sessions/${id}/messages`, {
        method: "POST",
        body: {
          content,
          ...(chart === null ? {} : { chart: chartSnapshotToWire(chart) }),
          ...(strategy === null ? {} : { strategy: strategyInViewToWire(strategy) }),
        },
        signal,
      });
      if (response.body === null) {
        throw new MarketDataError("unknown", "agent sent no stream body");
      }
      return readAgentStream(response.body);
    },

    async stopTurn(id, signal) {
      await http.send(`${httpBase}/sessions/${id}/stop`, { method: "POST", signal });
    },

    async chartCommand(after, signal) {
      const raw = await http.json<RawChartCommand | null>(
        `${httpBase}/chart?after=${after}`,
        { signal },
      );
      return raw === null ? null : mapChartCommand(raw);
    },

    async listDrawings(symbol, signal) {
      const raw = await http.json<RawDrawing[]>(
        `${httpBase}/drawings?symbol=${encodeURIComponent(symbol)}`,
        { signal },
      );
      return raw.map(mapDrawing).filter((drawing): drawing is AgentChartDrawing => drawing !== null);
    },

    async patchDrawing(id, patch, signal) {
      const raw = await http.json<RawDrawing>(`${httpBase}/drawings/${id}`, {
        method: "PATCH",
        body: drawingPatchToWire(patch),
        signal,
      });
      const mapped = mapDrawing(raw);
      if (mapped === null) {
        // The corrected drawing came back in a shape this terminal cannot draw. Skipping it the way a list
        // read does would leave the caller with nothing to show and no reason why.
        throw new MarketDataError("unknown", `drawing ${id} came back in an unknown shape`);
      }
      return mapped;
    },

    async deleteDrawing(id, signal) {
      await http.send(`${httpBase}/drawings/${id}`, { method: "DELETE", signal });
    },

    async usage(range, signal) {
      const params = new URLSearchParams();
      if (range.from !== undefined) params.set("from", new Date(range.from * 1000).toISOString());
      if (range.to !== undefined) params.set("to", new Date(range.to * 1000).toISOString());
      const query = params.toString();
      const raw = await http.json<RawUsageSummary>(
        `${httpBase}/usage${query ? `?${query}` : ""}`,
        { signal },
      );
      return mapUsageSummary(raw);
    },

    async getPrompt(signal) {
      const raw = await http.json<RawPrompt>(`${httpBase}/prompt`, { signal });
      return mapPrompt(raw);
    },

    async updatePrompt(withTools, withoutTools, signal) {
      const raw = await http.json<RawPrompt>(`${httpBase}/prompt`, {
        method: "PUT",
        body: { with_tools: withTools, without_tools: withoutTools },
        signal,
      });
      return mapPrompt(raw);
    },

    async transcribe(audio, signal) {
      const form = new FormData();
      form.append("file", audio, fileNameFor(audio));
      const raw = await http.json<RawTranscription>(`${httpBase}/transcriptions`, { method: "POST", body: form, signal });
      return raw.text;
    },
  };
}

/**
 * The one agent client the panel and the cost tab both use. Shares `identity` with `marketData.ts` rather
 * than minting a second one: same operator, and a second MSAL instance would be two copies of one sign-in.
 */
export const agentApi: AgentApi = createAgentApi(resolveEndpoints().workbenchHttp, workbenchIdentity);
