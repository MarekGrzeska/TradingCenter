import type { Bar } from "./types";

/** The ids whose newest value follows from the archive's last one and the drawn closes alone. Each formula
 *  here must stay the archive's own (`indicators/kernel.py`), or the line jumps when the next answer lands. */
const TAILED = new Set(["sma", "ema"]);

export function hasLiveTail(indicatorId: string): boolean {
  return TAILED.has(indicatorId);
}

/**
 * The value an average has on the newest drawn candle — forming, or closed a moment ago — while the archive's
 * answer still ends one candle before it. Computed here rather than asked for: a read per tick is what the
 * indicator window exists to avoid. Null when the answer is not exactly one candle behind, or there is too
 * little series to compute from.
 */
export function liveTail(
  indicatorId: string,
  params: Record<string, number>,
  settled: { time: number; value: number },
  series: readonly Bar[],
): { time: number; value: number } | null {
  const newest = series.at(-1);
  const previous = series.at(-2);
  if (!newest || !previous || previous.time !== settled.time) return null;
  const period = Math.trunc(params.period ?? Number.NaN);
  if (!(period >= 1)) return null;

  if (indicatorId === "ema") {
    const alpha = 2 / (period + 1);
    return { time: newest.time, value: settled.value + alpha * (newest.close - settled.value) };
  }
  if (indicatorId === "sma") {
    if (series.length < period) return null;
    let sum = 0;
    for (let i = series.length - period; i < series.length; i += 1) sum += series[i].close;
    return { time: newest.time, value: sum / period };
  }
  return null;
}
