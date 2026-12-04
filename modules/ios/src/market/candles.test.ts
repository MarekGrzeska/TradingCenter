import { backoffMs, CandleStream, translateFrame, type SocketLike, type StreamEvent } from "./candles.ts";
import { SignInRequired } from "../auth/session.ts";

const candle = (t: string, extra: object = {}) => ({ period_start: t, open: 1, high: 2, low: 0.5, close: 1.5, volume: null, ...extra });

describe("translateFrame", () => {
  it("turns a snapshot into settled bars and the forming one at the end", () => {
    const [event] = translateFrame(JSON.stringify({ kind: "snapshot", candles: [candle("2026-12-04T10:00:00Z")], forming: candle("2026-12-04T10:05:00Z") }));

    expect(event?.kind).toBe("snapshot");
    const bars = event?.kind === "snapshot" ? event.bars : [];
    expect(bars.map((b) => b.forming)).toEqual([false, true]);
    expect(bars[0]?.time).toBe(Date.parse("2026-12-04T10:00:00Z") / 1000);
  });

  it("drops a candle with no price rather than faking a zero, and ignores a frame it does not know", () => {
    expect(translateFrame(JSON.stringify({ kind: "snapshot", candles: [candle("2026-12-04T10:00:00Z", { open: null })], forming: null }))).toEqual([{ kind: "snapshot", bars: [] }]);
    expect(translateFrame(JSON.stringify({ kind: "future-thing" }))).toEqual([]);
    expect(translateFrame("not json")).toEqual([]);
  });

  it("carries the forming flag of a live candle", () => {
    const [event] = translateFrame(JSON.stringify({ kind: "candle", candle: candle("2026-12-04T10:05:00Z", { forming: true }) }));
    expect(event).toMatchObject({ kind: "bar", bar: { forming: true } });
  });
});

describe("backoffMs", () => {
  it("doubles from half a second to a ceiling of thirty", () => {
    expect([0, 1, 2, 3].map((n) => backoffMs(n, () => 0.5))).toEqual([500, 1000, 2000, 4000]);
    expect(backoffMs(20, () => 0.5)).toBe(30_000);
  });
});

class FakeSocket implements SocketLike {
  onopen: (() => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  onerror: (() => void) | null = null;
  onmessage: ((event: { data: unknown }) => void) | null = null;
  closed = false;
  constructor(readonly url: string) {}
  close() {
    this.closed = true;
  }
}

/** Lets the promises the stream awaits settle, without a timer (the tests with fake timers must not depend on one). */
const flush = async () => {
  for (let i = 0; i < 10; i++) await Promise.resolve();
};

function setup() {
  const sockets: FakeSocket[] = [];
  const events: StreamEvent[] = [];
  let tickets = 0;
  const stream = new CandleStream({
    urlFor: async () => `wss://x/ws?ticket=${++tickets}`,
    onEvent: (event) => events.push(event),
    createSocket: (url) => {
      const socket = new FakeSocket(url);
      sockets.push(socket);
      return socket;
    },
    random: () => 0.5,
  });
  return { stream, sockets, events, tickets: () => tickets };
}

describe("CandleStream", () => {
  it("asks for a new ticket for every connection and says connected on open", async () => {
    const { stream, sockets, events } = setup();
    stream.start();
    await flush();
    sockets[0]?.onopen?.();

    expect(sockets[0]?.url).toContain("ticket=1");
    expect(events.map((e) => (e.kind === "status" ? e.state : e.kind))).toEqual(["connecting", "connected"]);
  });

  it("closes the socket on pause and opens a new one with a new ticket on resume, holding nothing meanwhile", async () => {
    const { stream, sockets, tickets } = setup();
    stream.start();
    await flush();
    stream.pause();
    expect(sockets[0]?.closed).toBe(true);
    await flush();
    expect(sockets).toHaveLength(1);

    stream.resume();
    await flush();

    expect(sockets).toHaveLength(2);
    expect(tickets()).toBe(2);
  });

  it("reconnects after the socket drops, but not after a pause", async () => {
    jest.useFakeTimers();
    try {
      const { stream, sockets } = setup();
      stream.start();
      await jest.advanceTimersByTimeAsync(0);
      sockets[0]?.onclose?.({ code: 1006 });
      await jest.advanceTimersByTimeAsync(600);
      expect(sockets).toHaveLength(2);

      stream.pause();
      await jest.advanceTimersByTimeAsync(60_000);
      expect(sockets).toHaveLength(2);
    } finally {
      jest.useRealTimers();
    }
  });

  it("stops retrying when the session is over", async () => {
    const events: StreamEvent[] = [];
    const stream = new CandleStream({ urlFor: async () => { throw new SignInRequired(); }, onEvent: (e) => events.push(e), random: () => 0.5 });
    stream.start();
    await flush();

    expect(events.at(-1)).toMatchObject({ kind: "error" });
  });
});
