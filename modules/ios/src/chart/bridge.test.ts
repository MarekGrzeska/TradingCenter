import type { Bar } from "@tradingcenter/chart";
import { parseFromPage, snapshotMessages, SNAPSHOT_PART } from "./bridge.ts";

const bar = (time: number): Bar => ({ time, open: 1, high: 2, low: 0.5, close: 1.5, volume: null, forming: false });

describe("bridge", () => {
  it("sends a long snapshot in numbered parts that together hold every bar once", () => {
    const bars = Array.from({ length: SNAPSHOT_PART * 2 + 5 }, (_, i) => bar(i));

    const messages = snapshotMessages("MINUTE_5", bars);

    expect(messages).toHaveLength(3);
    expect(messages.map((m) => (m.kind === "snapshot" ? [m.part, m.parts] : null))).toEqual([[0, 3], [1, 3], [2, 3]]);
    expect(messages.flatMap((m) => (m.kind === "snapshot" ? m.bars : [])).map((b) => b.time)).toEqual(bars.map((b) => b.time));
  });

  it("sends an empty snapshot as one message", () => {
    expect(snapshotMessages("DAY", [])).toHaveLength(1);
  });

  it("reads what the page says and refuses what it does not", () => {
    expect(parseFromPage('{"kind":"ready"}')).toEqual({ kind: "ready" });
    expect(parseFromPage('{"kind":"nonsense"}')).toBeNull();
    expect(parseFromPage("not json")).toBeNull();
  });
});
