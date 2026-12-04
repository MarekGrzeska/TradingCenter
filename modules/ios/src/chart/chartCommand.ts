// What the agent set the chart to, applied on the phone. The cursor is the device's own — the terminal keeps one and the
// phone another, so neither replays what the other has already shown — and moves past a command even when part of it could
// not be applied, the same as the terminal's.
import type { ChartFocusRequest } from "@tradingcenter/chart";
import type { Http } from "../api/http.ts";
import type { components } from "../data/contract.agent.generated.ts";
import type { KeyValue } from "../storage.ts";
import { newKey, type Selection } from "../market/indicators.ts";

type Wire = components["schemas"];
export type AgentCommand = Wire["ChartCommandOut"];

export const CURSOR_KEY = "tradingcenter.agentChart.cursor";

export async function readCursor(store: KeyValue): Promise<number> {
  const n = Number(await store.get(CURSOR_KEY));
  return Number.isFinite(n) && n >= 0 ? n : 0;
}

export function createChartCommandApi(http: Http) {
  return {
    async since(after: number, signal: AbortSignal): Promise<AgentCommand | null> {
      return http.json<AgentCommand | null>(`/agent/chart?after=${after}`, { signal });
    },
  };
}

const epochOrNull = (iso: string | null): number | null => (iso === null ? null : Math.floor(Date.parse(iso) / 1000));

export interface Applied {
  symbol: string | null;
  resolution: string | null;
  selections: Selection[] | null;
  focus: ChartFocusRequest | null;
  /** What could not be applied, in words for the operator. */
  skipped: string[];
}

/** The command against what the archive collects: a symbol or interval it does not hold is skipped (an empty chart is worse than
 *  an unchanged one). `pairs` null means the archive could not say, and the pair half waits. */
export function planCommand(command: AgentCommand, current: { symbol: string; resolution: string }, pairs: { symbol: string; resolution: string }[] | null): Applied {
  const skipped: string[] = [];
  let symbol = command.symbol;
  let resolution = command.resolution;
  if (symbol !== null || resolution !== null) {
    if (pairs === null) {
      skipped.push(`${[symbol, resolution].filter(Boolean).join(" / ")} — archiwum nie powiedziało, co zbiera`);
      symbol = null;
      resolution = null;
    } else {
      const targetSymbol = symbol ?? current.symbol;
      const targetResolution = resolution ?? current.resolution;
      if (!pairs.some((p) => p.symbol === targetSymbol && p.resolution === targetResolution)) {
        skipped.push(`${targetSymbol} · ${targetResolution} — archiwum tego nie zbiera`);
        symbol = null;
        resolution = null;
      }
    }
  }
  const focus: ChartFocusRequest | null =
    command.focus === null
      ? null
      : { from: epochOrNull(command.focus.from), to: epochOrNull(command.focus.to), around: epochOrNull(command.focus.around), bars: command.focus.bars, lastBars: command.focus.last_bars };
  const selections = command.indicators === null ? null : command.indicators.map((i) => ({ key: newKey(), id: i.id, params: i.params, color: i.color }));
  return { symbol, resolution, selections, focus, skipped };
}
