// Small pure helpers the signals screens read their numbers through.

/** Whether an ISO time falls on the same local day as `now`. */
export function isToday(iso: string, now: Date): boolean {
  const d = new Date(iso);
  return d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth() && d.getDate() === now.getDate();
}

export const clock = (iso: string): string => new Date(iso).toLocaleTimeString("pl-PL", { hour: "2-digit", minute: "2-digit" });
export const dayAndClock = (iso: string): string => new Date(iso).toLocaleString("pl-PL", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

/** An equity curve reduced to at most `n` heights between 0 and 1, by taking the last value of each stretch; gaps (null) are skipped. */
export function sparkline(points: [number, number | null][], n: number): number[] {
  const values = points.flatMap(([, v]) => (v === null ? [] : [v]));
  if (values.length === 0) return [];
  const step = Math.max(1, Math.ceil(values.length / n));
  const sampled: number[] = [];
  for (let i = step - 1; i < values.length + step - 1; i += step) sampled.push(values[Math.min(i, values.length - 1)] as number);
  const lo = Math.min(...sampled);
  const hi = Math.max(...sampled);
  return sampled.map((v) => (hi === lo ? 0.5 : (v - lo) / (hi - lo)));
}

export const pct = (v: number | null | undefined, digits = 1): string => (v == null ? "—" : `${v.toFixed(digits)}%`);
export const num = (v: number | null | undefined, digits = 2): string => (v == null ? "—" : v.toFixed(digits));
