// Rynek: the chart of one instrument with live candles, intervals from what the archive collects, the instrument list, the
// indicators, the agent's drawings and what the agent sets the chart to. Landscape gives the chart the whole screen.
import { RESOLUTIONS, type ChartFocusRequest, type Resolution } from "@tradingcenter/chart";
import { useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Pressable, Text, useWindowDimensions, View } from "react-native";
import { useApp } from "../app-context.tsx";
import type { FromPage } from "../chart/bridge.ts";
import type { Applied } from "../chart/chartCommand.ts";
import { IslandChart, type IslandChartHandle } from "../chart/IslandChart.tsx";
import { DrawingSheet, IndicatorSheet, InstrumentSheet, IntervalSheet } from "../chart/Sheets.tsx";
import { Page } from "../components/ui.tsx";
import { createMarketApi } from "../market/candles.ts";
import { useCandleFeed } from "../market/useCandleFeed.ts";
import { useAgentChart, useDrawings, useIndicators, useOlderBars } from "../market/useChart.ts";
import { useChartTarget } from "../market/chartTarget.ts";
import { t } from "../strings.ts";
import { colors, radius, space, type } from "../theme.ts";

const SHORT: Record<Resolution, string> = { MINUTE: "M1", MINUTE_5: "M5", MINUTE_15: "M15", MINUTE_30: "M30", HOUR: "H1", HOUR_4: "H4", DAY: "D", WEEK: "W" };

export function MarketScreen() {
  const { workbench, config } = useApp();
  const market = useMemo(() => createMarketApi(workbench, config.workbenchUrl.replace(/^http/, "ws")), [workbench, config]);
  const chart = useRef<IslandChartHandle>(null);
  const [channel, setChannel] = useState<IslandChartHandle["channel"] | null>(null);
  const [symbol, setSymbol] = useState("US100");
  const [resolution, setResolution] = useState<Resolution>("MINUTE_5");
  const [sheet, setSheet] = useState<"instruments" | "intervals" | "indicators" | null>(null);
  const [editing, setEditing] = useState<number | null>(null);
  const [window, setWindow] = useState<{ from: number; to: number } | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [pendingFocus, setPendingFocus] = useState<ChartFocusRequest | null>(null);
  const { width, height } = useWindowDimensions();
  const landscape = width > height;

  const pairs = useQuery({ queryKey: ["pairs"], queryFn: ({ signal }) => market.pairs(signal), staleTime: 60_000 });
  const symbols = useMemo(() => [...new Set((pairs.data ?? []).map((p) => p.symbol))].sort(), [pairs.data]);
  const held = useMemo(() => new Set((pairs.data ?? []).filter((p) => p.symbol === symbol).map((p) => p.resolution)), [pairs.data, symbol]);
  // Before the archive answers, the chart still has its one interval.
  const intervals = useMemo(() => RESOLUTIONS.filter((r) => held.has(r) || (held.size === 0 && r === resolution)), [held, resolution]);

  // An instrument the archive does not collect in this interval moves to the nearest one it does, not to an empty series.
  useEffect(() => {
    if (held.size === 0 || held.has(resolution)) return;
    const at = RESOLUTIONS.indexOf(resolution);
    const nearest = RESOLUTIONS.filter((r) => held.has(r)).sort((a, b) => Math.abs(RESOLUTIONS.indexOf(a) - at) - Math.abs(RESOLUTIONS.indexOf(b) - at))[0];
    if (nearest !== undefined) setResolution(nearest);
  }, [held, resolution]);

  const feed = useCandleFeed(market, symbol, resolution, channel);
  const olderBars = useOlderBars(market, symbol, resolution, channel);
  const { api: drawingsApi, drawings, refresh } = useDrawings(workbench, symbol, channel);
  const indicators = useIndicators(workbench, symbol, resolution, channel, window);

  // A focus is shown on the series it was meant for: it waits for that series' snapshot.
  useEffect(() => {
    if (pendingFocus === null || channel === null || feed.loaded !== `${symbol}:${resolution}`) return;
    channel.send({ kind: "focus", request: pendingFocus });
    setPendingFocus(null);
  }, [pendingFocus, channel, feed.loaded, symbol, resolution]);

  const show = useCallback(
    (to: { symbol?: string | null; resolution?: string | null; focus?: ChartFocusRequest | null }) => {
      if (to.symbol) setSymbol(to.symbol);
      if (to.resolution && (RESOLUTIONS as readonly string[]).includes(to.resolution)) setResolution(to.resolution as Resolution);
      if (to.focus) setPendingFocus(to.focus);
    },
    [],
  );

  useAgentChart(workbench, market, { symbol, resolution }, (applied: Applied) => {
    show(applied);
    if (applied.selections !== null) indicators.choose(applied.selections);
    const said = [applied.symbol, applied.resolution, applied.selections === null ? null : t.chart.indicators, applied.focus === null ? null : "kadr"].filter(Boolean);
    setNote(applied.skipped.length > 0 ? `${t.chart.skipped}: ${applied.skipped.join("; ")}` : said.length > 0 ? `${t.chart.commandApplied}: ${said.join(", ")}` : null);
  });
  useChartTarget(show);

  const onPage = (message: FromPage) => {
    if (message.kind === "window") setWindow({ from: message.from, to: message.to });
    else if (message.kind === "older") olderBars(message.before);
    else if (message.kind === "tap") {
      setEditing(message.drawingId);
      channel?.send({ kind: "select", id: message.drawingId });
    }
  };

  const closeDrawing = () => {
    setEditing(null);
    channel?.send({ kind: "select", id: null });
  };
  const editedDrawing = drawings.find((d) => d.id === editing) ?? null;

  return (
    <Page style={{ padding: 0, gap: 0 }}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: space.s, paddingHorizontal: space.l, paddingVertical: landscape ? space.xs : space.m }}>
        <Pressable accessibilityRole="button" accessibilityLabel={`${t.chart.instruments}: ${symbol}`} onPress={() => setSheet("instruments")} style={{ minHeight: 44, justifyContent: "center" }}>
          <Text style={{ ...type.heading, color: colors.text }}>{symbol} ▾</Text>
        </Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel={`${t.chart.intervals}: ${SHORT[resolution]}`} onPress={() => setSheet("intervals")} style={{ minHeight: 44, justifyContent: "center", flex: 1 }}>
          <Text style={{ ...type.heading, color: colors.text }}>{SHORT[resolution]} ▾</Text>
        </Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel={t.chart.indicators} onPress={() => setSheet("indicators")} style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: space.s }}>
          <Text style={{ ...type.small, fontWeight: "600", color: indicators.failed.length > 0 ? colors.warn : colors.accent }}>ƒ {indicators.selections.length}</Text>
        </Pressable>
        <Text style={{ ...type.small, color: feed.state === "connected" ? colors.up : colors.muted }}>{feed.error ?? t.market[feed.state]}</Text>
      </View>
      {note === null ? null : (
        <Pressable onPress={() => setNote(null)} accessibilityLabel={note}>
          <Text style={{ ...type.small, color: colors.muted, paddingHorizontal: space.l, paddingBottom: space.s }}>{note}</Text>
        </Pressable>
      )}
      <View style={{ flex: 1 }} onLayout={() => setChannel(chart.current?.channel ?? null)}>
        <IslandChart ref={chart} onPage={onPage} />
      </View>

      {sheet === "instruments" ? (
        <InstrumentSheet
          symbols={symbols.length > 0 ? symbols : [symbol]}
          current={symbol}
          onPick={(s) => {
            setSheet(null);
            setSymbol(s);
          }}
          onClose={() => setSheet(null)}
        />
      ) : null}
      {sheet === "intervals" ? (
        <IntervalSheet
          intervals={intervals}
          current={resolution}
          label={(r) => SHORT[r as Resolution]}
          onPick={(r) => {
            setSheet(null);
            setResolution(r as Resolution);
          }}
          onClose={() => setSheet(null)}
        />
      ) : null}
      {sheet === "indicators" ? <IndicatorSheet catalogue={indicators.catalogue} selections={indicators.selections} failed={indicators.failed} onChange={indicators.choose} onClose={() => setSheet(null)} /> : null}
      {editedDrawing === null ? null : (
        <DrawingSheet
          drawing={editedDrawing}
          onSave={async (patch) => {
            await drawingsApi.patch(editedDrawing.id, patch);
            await refresh();
          }}
          onDelete={async () => {
            await drawingsApi.remove(editedDrawing.id);
            await refresh();
          }}
          onClose={closeDrawing}
        />
      )}
    </Page>
  );
}
