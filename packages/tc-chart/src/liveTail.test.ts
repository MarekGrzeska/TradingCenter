import { describe, expect, it } from "vitest";
import { hasLiveTail, liveTail } from "./liveTail";
import type { Bar } from "./types";

function bar(time: number, close: number, forming = false): Bar {
  return { time, open: close, high: close, low: close, close, volume: null, forming };
}

const series = [bar(100, 10), bar(200, 12), bar(300, 14), bar(400, 20, true)];

describe("liveTail", () => {
  it("extends an EMA by one step of its own recursion", () => {
    // alpha = 2 / (3 + 1) = 0.5
    expect(liveTail("ema", { period: 3 }, { time: 300, value: 13 }, series)).toEqual({ time: 400, value: 16.5 });
  });

  it("averages an SMA over the newest closes, the forming one included", () => {
    expect(liveTail("sma", { period: 3 }, { time: 300, value: 12 }, series)).toEqual({
      time: 400,
      value: (12 + 14 + 20) / 3,
    });
  });

  it("extends a candle that has just closed as well as one still forming", () => {
    const closed = [...series.slice(0, 3), bar(400, 20)];
    expect(liveTail("ema", { period: 3 }, { time: 300, value: 13 }, closed)?.time).toBe(400);
  });

  it("says nothing unless the answer ends exactly one candle before the newest", () => {
    expect(liveTail("ema", { period: 3 }, { time: 200, value: 13 }, series)).toBeNull();
    expect(liveTail("ema", { period: 3 }, { time: 400, value: 13 }, series)).toBeNull();
  });

  it("says nothing for an SMA longer than the drawn series", () => {
    expect(liveTail("sma", { period: 5 }, { time: 300, value: 12 }, series)).toBeNull();
  });

  it("tails only the averages it knows the formula of", () => {
    expect(hasLiveTail("wma")).toBe(false);
    expect(liveTail("wma", { period: 3 }, { time: 300, value: 12 }, series)).toBeNull();
  });
});
