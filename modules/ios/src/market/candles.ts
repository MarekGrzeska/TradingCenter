// The candle archive as the phone reads it: history over REST, and one live subscription that opens with a snapshot. The
// shell owns the socket — the token, the one-time ticket, the backoff and the pause while the app is in the background —
// and the chart page only draws what it is sent (design D2).
import type { Bar, Resolution } from "@tradingcenter/chart";
import type { Http } from "../api/http.ts";
import { classify } from "../api/http.ts";
import type { components } from "../data/contract.generated.ts";

type Wire = components["schemas"];

export type StreamEvent =
  | { kind: "snapshot"; bars: Bar[] }
  | { kind: "bar"; bar: Bar }
  | { kind: "status"; state: "connecting" | "connected" | "reconnecting" | "closed" }
  | { kind: "error"; message: string };

const epoch = (iso: string): number => Math.floor(Date.parse(iso) / 1000);

function toBar(raw: Wire["Candle"] | Wire["CandleOut"], forming: boolean): Bar | null {
  if (raw.open === null || raw.high === null || raw.low === null || raw.close === null) return null;
  return { time: epoch("time" in raw ? raw.time : raw.period_start), open: raw.open, high: raw.high, low: raw.low, close: raw.close, volume: raw.volume, forming };
}

/** The archive's subscription frames in the app's vocabulary. A frame of a kind the archive adds one day yields nothing. */
export function translateFrame(raw: string): StreamEvent[] {
  let message: Record<string, unknown>;
  try {
    message = JSON.parse(raw) as Record<string, unknown>;
  } catch {
    return [];
  }
  if (message["kind"] === "snapshot") {
    const bars = ((message["candles"] ?? []) as Wire["Candle"][]).map((c) => toBar(c, false)).filter((b): b is Bar => b !== null);
    const forming = message["forming"] ? toBar(message["forming"] as Wire["Candle"], true) : null;
    return [{ kind: "snapshot", bars: forming === null ? bars : [...bars, forming] }];
  }
  if (message["kind"] === "candle") {
    const candle = message["candle"] as Wire["Candle"] | undefined;
    const bar = candle === undefined ? null : toBar(candle, Boolean(candle.forming));
    return bar === null ? [] : [{ kind: "bar", bar }];
  }
  return [];
}

export interface MarketApi {
  history(symbol: string, resolution: Resolution, from: number, to: number, signal: AbortSignal): Promise<Bar[]>;
  pairs(signal: AbortSignal): Promise<Wire["TrackedPairOut"][]>;
  /** A fresh address for one connection: the ticket is single-use, so every attempt asks again. */
  streamUrl(symbol: string, resolution: Resolution): Promise<string>;
}

const TICKET_TIMEOUT_MS = 5_000;

export function createMarketApi(http: Http, wsBase: string): MarketApi {
  return {
    async history(symbol, resolution, from, to, signal) {
      const query = `?resolution=${resolution}&from=${encodeURIComponent(new Date(from * 1000).toISOString())}&to=${encodeURIComponent(new Date(to * 1000).toISOString())}`;
      const raw = await http.json<Wire["CandlesOut"]>(`/market/candles/${encodeURIComponent(symbol)}${query}`, { signal });
      return raw.candles.map((c) => toBar(c, false)).filter((b): b is Bar => b !== null);
    },
    async pairs(signal) {
      return http.json<Wire["TrackedPairOut"][]>("/market/pairs", { signal });
    },
    async streamUrl(symbol, resolution) {
      const abort = new AbortController();
      const deadline = setTimeout(() => abort.abort(), TICKET_TIMEOUT_MS);
      try {
        const issued = await http.json<Wire["StreamTicketOut"]>("/market/stream-tickets", { method: "POST", signal: abort.signal });
        return `${wsBase}/market/ws/candles?symbol=${encodeURIComponent(symbol)}&resolution=${resolution}&ticket=${encodeURIComponent(issued.ticket)}`;
      } finally {
        clearTimeout(deadline);
      }
    },
  };
}

export interface SocketLike {
  onopen: (() => void) | null;
  onclose: ((event: { code: number }) => void) | null;
  onerror: (() => void) | null;
  onmessage: ((event: { data: unknown }) => void) | null;
  close(): void;
}

/** min(30 s, 2^attempt × 0.5 s), ±20% so a phone and a terminal reconnecting together do not arrive in the same instant. */
export function backoffMs(attempt: number, random: () => number): number {
  return Math.round(Math.min(30_000, 2 ** attempt * 500) * (0.8 + random() * 0.4));
}

export interface StreamOptions {
  urlFor(): Promise<string>;
  onEvent(event: StreamEvent): void;
  createSocket?: (url: string) => SocketLike;
  random?: () => number;
}

/**
 * One subscription with a pause. `pause()` closes the socket and stops reconnecting (the app is in the background and
 * must not hold a connection or a ticket); `resume()` opens a new one, which begins with a snapshot — so coming back
 * always shows a fresh series and there is no gap to fill.
 */
export class CandleStream {
  private socket: SocketLike | null = null;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private attempt = 0;
  private everConnected = false;
  private running = false;
  /** Bumped on every open and every pause, so an attempt that was in flight when it happened knows it is stale. */
  private generation = 0;

  constructor(private readonly options: StreamOptions) {}

  start(): void {
    if (this.running) return;
    this.running = true;
    this.attempt = 0;
    void this.open();
  }

  pause(): void {
    this.running = false;
    this.generation += 1;
    if (this.timer !== null) clearTimeout(this.timer);
    this.timer = null;
    this.drop();
    this.options.onEvent({ kind: "status", state: "closed" });
  }

  resume(): void {
    this.start();
  }

  private drop(): void {
    const socket = this.socket;
    this.socket = null;
    if (socket === null) return;
    socket.onopen = socket.onclose = socket.onerror = socket.onmessage = null;
    socket.close();
  }

  private async open(): Promise<void> {
    const generation = ++this.generation;
    this.options.onEvent({ kind: "status", state: this.everConnected ? "reconnecting" : "connecting" });
    let url: string;
    try {
      url = await this.options.urlFor();
    } catch (error) {
      if (generation !== this.generation) return;
      // Signed out: no attempt can produce an address, so stop rather than retry for ever.
      if (classify(error) === "session") {
        this.running = false;
        this.options.onEvent({ kind: "error", message: "sesja wygasła" });
        return;
      }
      this.retry();
      return;
    }
    if (generation !== this.generation) return;
    const socket = (this.options.createSocket ?? ((u) => new WebSocket(u) as unknown as SocketLike))(url);
    this.socket = socket;
    socket.onopen = () => {
      this.attempt = 0;
      this.everConnected = true;
      this.options.onEvent({ kind: "status", state: "connected" });
    };
    socket.onmessage = (event) => {
      if (typeof event.data !== "string") return;
      for (const translated of translateFrame(event.data)) this.options.onEvent(translated);
    };
    socket.onclose = () => {
      if (generation !== this.generation) return;
      this.socket = null;
      this.retry();
    };
    socket.onerror = () => undefined;
  }

  private retry(): void {
    if (!this.running) return;
    const wait = backoffMs(this.attempt++, this.options.random ?? Math.random);
    this.options.onEvent({ kind: "status", state: "reconnecting" });
    this.timer = setTimeout(() => {
      this.timer = null;
      if (this.running) void this.open();
    }, wait);
  }
}
