// What the chart screen keeps in step with the page, one hook each: older candles on request, the agent's drawings, the
// indicators of this instrument, and what the agent set the chart to.
import { RESOLUTION_SECONDS, type Resolution } from "@tradingcenter/chart";
import { useIsFocused } from "expo-router";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { Http } from "../api/http.ts";
import type { Channel } from "../chart/channel.ts";
import { createChartCommandApi, planCommand, readCursor, CURSOR_KEY, type Applied } from "../chart/chartCommand.ts";
import { createDrawingsApi } from "../chart/drawings.ts";
import { deviceStorage, type KeyValue } from "../storage.ts";
import type { MarketApi } from "./candles.ts";
import { buildLayers, createIndicatorApi, loadSelections, saveSelections, type Selection } from "./indicators.ts";

const OLDER_PAGE_BARS = 500;
export const COMMAND_POLL_MS = 15_000;

/** Reads a page of earlier candles when the page asks, one at a time, and stops asking once the archive has nothing older. */
export function useOlderBars(api: MarketApi, symbol: string, resolution: Resolution, channel: Channel | null): (before: number) => void {
  const busy = useRef(false);
  const exhausted = useRef(false);
  useEffect(() => {
    exhausted.current = false;
    busy.current = false;
  }, [symbol, resolution]);
  return useCallback(
    (before: number) => {
      if (channel === null || busy.current || exhausted.current) return;
      busy.current = true;
      const from = before - OLDER_PAGE_BARS * RESOLUTION_SECONDS[resolution];
      api
        .history(symbol, resolution, from, before, new AbortController().signal)
        .then((bars) => {
          const older = bars.filter((b) => b.time < before);
          if (older.length === 0) exhausted.current = true;
          else channel.send({ kind: "older", bars: older });
        })
        .catch(() => undefined)
        .finally(() => {
          busy.current = false;
        });
    },
    [api, symbol, resolution, channel],
  );
}

export function useDrawings(workbench: Http, symbol: string, channel: Channel | null) {
  const api = useMemo(() => createDrawingsApi(workbench), [workbench]);
  const focused = useIsFocused();
  const query = useQuery({ queryKey: ["drawings", symbol], queryFn: ({ signal }) => api.list(symbol, signal), refetchInterval: focused ? 30_000 : false });
  const drawings = query.data;
  useEffect(() => {
    if (channel !== null && drawings !== undefined) channel.send({ kind: "drawings", items: drawings.filter((d) => !d.hidden) });
  }, [channel, drawings]);
  return { api, drawings: drawings ?? [], refresh: query.refetch };
}

/** The chosen indicators of this instrument, remembered on the device, computed over the window the page reports. */
export function useIndicators(workbench: Http, symbol: string, resolution: Resolution, channel: Channel | null, window: { from: number; to: number } | null, store: KeyValue = deviceStorage) {
  const api = useMemo(() => createIndicatorApi(workbench), [workbench]);
  const [selections, setSelections] = useState<Selection[]>([]);
  const [failed, setFailed] = useState<string[]>([]);
  const loadedFor = useRef<string | null>(null);

  useEffect(() => {
    let live = true;
    loadedFor.current = null;
    void loadSelections(store, symbol).then((saved) => {
      if (!live) return;
      loadedFor.current = symbol;
      setSelections(saved);
    });
    return () => {
      live = false;
    };
  }, [store, symbol]);

  const choose = useCallback(
    (next: Selection[]) => {
      setSelections(next);
      void saveSelections(store, symbol, next);
    },
    [store, symbol],
  );

  const catalogue = useQuery({ queryKey: ["indicator-catalogue"], queryFn: ({ signal }) => api.catalogue(signal), staleTime: 60 * 60 * 1000 });
  const specsKey = selections.map((s) => `${s.key}|${s.id}|${JSON.stringify(s.params)}`).join(";");

  useEffect(() => {
    if (channel === null) return;
    if (selections.length === 0) {
      channel.send({ kind: "indicators", times: [], layers: [] });
      setFailed([]);
      return;
    }
    if (window === null || catalogue.data === undefined) return;
    const abort = new AbortController();
    api
      .compute(symbol, resolution, window.from, window.to, selections, abort.signal)
      .then((answer) => {
        const built = buildLayers(selections, catalogue.data ?? [], answer);
        // Colour is not part of the answer: a layer the operator coloured keeps it, one without takes the page's cycle.
        channel.send({ kind: "indicators", times: built.times, layers: built.layers });
        setFailed(built.failed);
      })
      .catch((error: unknown) => {
        if (!abort.signal.aborted) setFailed([error instanceof Error ? error.message : "wskaźniki"]);
      });
    return () => abort.abort();
    // `selections` enter through `specsKey`: a colour changes no answer and costs no read.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [api, symbol, resolution, channel, window?.from, window?.to, specsKey, catalogue.data]);

  return { selections, choose, catalogue: catalogue.data ?? [], failed };
}

/** What the agent set the chart to since this device last looked, applied while the tab is on screen. */
export function useAgentChart(
  workbench: Http,
  market: MarketApi,
  current: { symbol: string; resolution: Resolution },
  apply: (applied: Applied) => void,
  store: KeyValue = deviceStorage,
) {
  const focused = useIsFocused();
  const client = useQueryClient();
  const currentRef = useRef(current);
  currentRef.current = current;
  const applyRef = useRef(apply);
  applyRef.current = apply;

  useEffect(() => {
    if (!focused) return;
    const api = createChartCommandApi(workbench);
    let stopped = false;
    const look = async () => {
      let command;
      try {
        command = await api.since(await readCursor(store), new AbortController().signal);
      } catch {
        return;
      }
      if (command === null || stopped) return;
      let pairs: { symbol: string; resolution: string }[] | null = null;
      try {
        pairs = await client.fetchQuery({ queryKey: ["pairs"], queryFn: () => market.pairs(new AbortController().signal), staleTime: 60_000 });
      } catch {
        // The archive could not say what it collects: the pair half waits, and the cursor stays, so it is tried again.
        applyRef.current(planCommand(command, currentRef.current, null));
        return;
      }
      applyRef.current(planCommand(command, currentRef.current, pairs));
      await store.set(CURSOR_KEY, String(command.sequence));
    };
    void look();
    const timer = setInterval(() => void look(), COMMAND_POLL_MS);
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [focused, workbench, market, client, store]);
}
