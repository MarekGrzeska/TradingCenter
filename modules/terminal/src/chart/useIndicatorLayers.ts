import { useCallback, useEffect, useRef, type RefObject } from "react";
import {
  HistogramSeries,
  LineSeries,
  LineStyle,
  createSeriesMarkers,
  type IChartApi,
  type IPaneApi,
  type IPriceLine,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  type LineData,
  type HistogramData,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
  type WhitespaceData,
} from "lightweight-charts";
import type { Bar, IndicatorCatalogueEntry } from "../data/types";
import { RayPrimitive, hasLiveTail, liveTail } from "@tradingcenter/chart";
import { TimeProfilePrimitive, type ProfileBar } from "@tradingcenter/chart";
import { ZonePrimitive, type DrawnZone } from "@tradingcenter/chart";
import { assignLineColors, drawnInstances } from "./chartLines";
import type { useIndicators } from "./indicators/useIndicators";
import { readChartColors, type ChartColors } from "@tradingcenter/chart";

const OWN_PANE_STRETCH = 1;

/** A drawn line whose newest candle this chart extends by itself, and the archive's last value it extends. */
interface TailSource {
  series: ISeriesApi<"Line">;
  indicatorId: string;
  params: Record<string, number>;
  settled: { time: number; value: number };
}

/**
 * One series, pane, marker plugin or primitive per instance, keyed by the instance — the same entry chosen
 * twice draws twice. `clear()` only empties the maps; `chart.remove()` has already freed what they held.
 */
export function useIndicatorLayers({
  chartRef,
  seriesRef,
  colorsRef,
  indicatorsState,
  catalogueById,
  instanceColors,
  barsRef,
  latestBar,
}: {
  chartRef: RefObject<IChartApi | null>;
  seriesRef: RefObject<ISeriesApi<"Candlestick"> | null>;
  barsRef: RefObject<Bar[]>;
  /** Moves once a frame with the live edge; what makes the tails follow the forming candle. */
  latestBar: Bar | null;
  colorsRef: RefObject<ChartColors | null>;
  indicatorsState: ReturnType<typeof useIndicators>;
  catalogueById: Map<string, IndicatorCatalogueEntry>;
  /** The colour each instance was given by hand, by instance key. */
  instanceColors: Map<string, string | null>;
}): { clear(): void } {
  // One series per (indicator, params, line key) — Line unless the line asks for
  // a histogram (MACD's, so far) — see the sync effect below.
  const indicatorSeriesRef = useRef<Map<string, ISeriesApi<"Line"> | ISeriesApi<"Histogram">>>(
    new Map(),
  );
  // One pane per (indicator, params) whose `render.pane` is "own": RSI and MACD each get a row rather
  // than sharing one oscillator pane between indicators that disagree about scale.
  const ownPanesRef = useRef<Map<string, IPaneApi<Time>>>(new Map());
  // The catalogue's reference-level hint (RSI's 30/70, …) drawn once per (indicator, params) — the levels
  // never change while the selection is active, only the lines they sit behind do.
  const levelLinesRef = useRef<
    Map<string, { series: ISeriesApi<"Line"> | ISeriesApi<"Histogram">; lines: IPriceLine[] }>
  >(new Map());
  // One `createSeriesMarkers` plugin per (indicator, params) whose output is `markers`, attached to the
  // price series: `canDrawIndicator` only offers markers/levels entries drawn on it.
  const markerPluginsRef = useRef<Map<string, ISeriesMarkersPluginApi<Time>>>(new Map());
  // One `RayPrimitive` per (indicator, params) whose output is `levels` and whose style is not a histogram,
  // replacing its levels wholesale on every recompute rather than being torn down and rebuilt.
  const rayPrimitivesRef = useRef<Map<string, RayPrimitive>>(new Map());
  // One `ZonePrimitive` per (indicator, params) whose output is `zones` —
  // `range_gap`, `body_gap`, `session_range_*`, `opening_range` (task 4.7).
  const zonePrimitivesRef = useRef<Map<string, ZonePrimitive>>(new Map());
  // One `TimeProfilePrimitive` per (indicator, params) whose `levels` render as a histogram —
  // `time_profile`, the one entry that draws one rather than reference rays.
  const timeProfilePrimitivesRef = useRef<Map<string, TimeProfilePrimitive>>(new Map());
  // The archive's answer ends on the last closed candle and is not asked again per tick; these lines get
  // their newest point here instead, rebuilt with every answer.
  const tailSourcesRef = useRef<TailSource[]>([]);

  const drawTails = useCallback(() => {
    const series = barsRef.current;
    for (const source of tailSourcesRef.current) {
      const tail = liveTail(source.indicatorId, source.params, source.settled, series);
      if (tail) source.series.update({ time: tail.time as UTCTimestamp, value: tail.value });
    }
  }, [barsRef]);

  // Keyed by the instance, so the same entry chosen twice draws twice and changing one instance's period
  // moves its own line rather than tearing a series down and building it again.
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    const colors = colorsRef.current ?? readChartColors();

    const active = new Set<string>();
    const activeOwnPanes = new Set<string>();
    const activeResults = new Set<string>();

    // The snapshot's own pairing: `results[i]` answers `selections[i]` (`market-data-indicators` spec,
    // "Kolejność wyników"). Nothing else binds them — two instances with the same params are identical on the wire.
    const drawable = drawnInstances(
      indicatorsState.selections,
      indicatorsState.results,
      catalogueById,
    );
    const lineColors = assignLineColors(drawable, colors, instanceColors);
    const tailSources: TailSource[] = [];

    for (const { selection, result, entry } of drawable) {
      const ownPaneKey = selection.key;
      const colorsForInstance = lineColors.get(selection.key) ?? colors.indicatorLines;

      if (entry.output === "markers") {
        if (!result.markers) continue;
        activeResults.add(ownPaneKey);
        const priceSeries = seriesRef.current;
        if (!priceSeries) continue;
        const color = colorsForInstance[0];
        const markers: SeriesMarker<Time>[] = result.markers.map((point) =>
          point.price === null
            ? { time: point.time as UTCTimestamp, position: "inBar", shape: "circle", color, text: point.label }
            : {
                time: point.time as UTCTimestamp,
                position: "atPriceMiddle",
                price: point.price,
                shape: "circle",
                color,
                text: point.label,
              },
        );
        let plugin = markerPluginsRef.current.get(ownPaneKey);
        if (!plugin) {
          plugin = createSeriesMarkers(priceSeries, []);
          markerPluginsRef.current.set(ownPaneKey, plugin);
        }
        plugin.setMarkers(markers);
        continue;
      }

      if (entry.output === "levels" && entry.render.style === "histogram") {
        // `time_profile`, so far the only entry pairing levels with a histogram panel instead of the
        // reference rays every other `levels` entry draws.
        if (!result.levels) continue;
        activeResults.add(ownPaneKey);
        const priceSeries = seriesRef.current;
        if (!priceSeries) continue;
        // `indicatorLines[0]` is `--color-accent`, reused rather than drawn from the per-line cycle: the
        // point of control is one highlight, not a series of same-role lines that must stay distinguishable.
        const profileColors = { bar: colors.inkMuted, pointOfControl: colors.indicatorLines[0] };
        let profile = timeProfilePrimitivesRef.current.get(ownPaneKey);
        if (!profile) {
          profile = new TimeProfilePrimitive(profileColors);
          priceSeries.attachPrimitive(profile);
          timeProfilePrimitivesRef.current.set(ownPaneKey, profile);
        }
        profile.setColors(profileColors);
        // `VAH`/`VAL` carry `count: null` — summary edges, not buckets, and the histogram has nothing to
        // draw for them (`ProfileBar`'s own doc).
        const bars: ProfileBar[] = result.levels
          .filter((level) => level.count !== null)
          .map((level) => ({
            price: level.price,
            count: level.count as number,
            isPointOfControl: level.label === "POC",
          }));
        profile.setBars(bars);
        continue;
      }

      if (entry.output === "levels") {
        if (!result.levels) continue;
        activeResults.add(ownPaneKey);
        const priceSeries = seriesRef.current;
        if (!priceSeries) continue;
        const color = colorsForInstance[0];
        let ray = rayPrimitivesRef.current.get(ownPaneKey);
        if (!ray) {
          ray = new RayPrimitive(color);
          priceSeries.attachPrimitive(ray);
          rayPrimitivesRef.current.set(ownPaneKey, ray);
        }
        ray.setColor(color);
        ray.setLevels(
          result.levels.map((level) => ({
            time: level.from as UTCTimestamp,
            price: level.price,
            label: level.label,
          })),
        );
        continue;
      }

      if (entry.output === "zones") {
        if (!result.zones) continue;
        activeResults.add(ownPaneKey);
        const priceSeries = seriesRef.current;
        if (!priceSeries) continue;
        let zonePrimitive = zonePrimitivesRef.current.get(ownPaneKey);
        if (!zonePrimitive) {
          zonePrimitive = new ZonePrimitive({ bullish: colors.up, bearish: colors.down, neutral: colors.inkMuted });
          priceSeries.attachPrimitive(zonePrimitive);
          zonePrimitivesRef.current.set(ownPaneKey, zonePrimitive);
        }
        zonePrimitive.setColors({ bullish: colors.up, bearish: colors.down, neutral: colors.inkMuted });
        const zones: DrawnZone[] = result.zones.map((zone) => ({
          from: zone.from as UTCTimestamp,
          to: zone.to === null ? null : (zone.to as UTCTimestamp),
          top: zone.top,
          bottom: zone.bottom,
          direction: zone.direction,
        }));
        zonePrimitive.setZones(zones);
        continue;
      }

      // entry.output === "lines" from here on — `canDrawIndicator` refuses
      // every other combination.
      if (!result.lines) continue;
      activeResults.add(ownPaneKey);

      let paneIndex: number | undefined;
      if (entry.render.pane === "own") {
        activeOwnPanes.add(ownPaneKey);
        let pane = ownPanesRef.current.get(ownPaneKey);
        if (!pane) {
          // `preserveEmptyPane: true`, or the chart removes a pane the moment its last series does and
          // races the `removePane` below — which threw. Removal stays owned by the cleanup loop alone.
          pane = chart.addPane(true);
          pane.setStretchFactor(OWN_PANE_STRETCH);
          ownPanesRef.current.set(ownPaneKey, pane);
        }
        paneIndex = pane.paneIndex();
      }

      let firstLine: ISeriesApi<"Line"> | ISeriesApi<"Histogram"> | undefined;
      const lines = result.lines;

      entry.lines.forEach((lineSpec, lineIndex) => {
        const key = `${selection.key}|${lineSpec.key}`;
        active.add(key);
        const values = lines[lineSpec.key] ?? [];
        // A line overrides the entry's own style for itself alone — MACD's
        // histogram sitting beside two ordinary lines in the same entry.
        const style = lineSpec.style ?? entry.render.style;

        let series = indicatorSeriesRef.current.get(key);
        if (style === "histogram") {
          const points: (HistogramData<Time> | WhitespaceData<Time>)[] = indicatorsState.times.map(
            (time, i) => {
              const value = values[i];
              return value === null || value === undefined
                ? { time: time as UTCTimestamp }
                : { time: time as UTCTimestamp, value, color: value >= 0 ? colors.up : colors.down };
            },
          );
          if (!series) {
            series = chart.addSeries(
              HistogramSeries,
              {
                lastValueVisible: false,
                priceLineVisible: false,
                ...(entry.render.autoscale ? {} : { autoscaleInfoProvider: () => null }),
              },
              paneIndex,
            );
            indicatorSeriesRef.current.set(key, series);
          }
          series.setData(points);
        } else {
          const points: (LineData<Time> | WhitespaceData<Time>)[] = indicatorsState.times.map(
            (time, i) => {
              const value = values[i];
              return value === null || value === undefined
                ? { time: time as UTCTimestamp }
                : { time: time as UTCTimestamp, value };
            },
          );
          if (!series) {
            series = chart.addSeries(
              LineSeries,
              {
                color: colorsForInstance[lineIndex],
                lineWidth: 1,
                lastValueVisible: false,
                priceLineVisible: false,
                ...(entry.render.autoscale ? {} : { autoscaleInfoProvider: () => null }),
              },
              paneIndex,
            );
            indicatorSeriesRef.current.set(key, series);
          } else {
            // Recolouring an instance is not a recompute: the operator picks a swatch and
            // the line it stands for changes on the spot, without another read.
            series.applyOptions({ color: colorsForInstance[lineIndex] });
          }
          series.setData(points);
          const settledTime = indicatorsState.times.at(-1);
          const settledValue = values.at(-1);
          if (hasLiveTail(entry.id) && settledTime !== undefined && typeof settledValue === "number") {
            tailSources.push({
              // This branch drew a line: the key carries its style, so the series it maps to is a line one.
              series: series as ISeriesApi<"Line">,
              indicatorId: entry.id,
              params: selection.params,
              settled: { time: settledTime, value: settledValue },
            });
          }
        }
        firstLine ??= series;
      });

      // Reference levels (RSI's 30/70, …) drawn once per instance on whichever line is first: every line
      // an entry declares shares that pane's one price scale.
      const anchor = firstLine;
      if (entry.render.levels.length > 0 && anchor && !levelLinesRef.current.has(ownPaneKey)) {
        const priceLines = entry.render.levels.map((level) =>
          anchor.createPriceLine({
            price: level,
            color: colors.inkMuted,
            lineWidth: 1,
            lineStyle: LineStyle.Dashed,
            axisLabelVisible: true,
            title: "",
          }),
        );
        levelLinesRef.current.set(ownPaneKey, { series: anchor, lines: priceLines });
      }
    }

    tailSourcesRef.current = tailSources;
    drawTails();

    for (const [key, line] of indicatorSeriesRef.current) {
      if (active.has(key)) continue;
      chart.removeSeries(line);
      indicatorSeriesRef.current.delete(key);
    }

    for (const [ownPaneKey, pane] of ownPanesRef.current) {
      if (activeOwnPanes.has(ownPaneKey)) continue;
      // Belt and braces beside `preserveEmptyPane`: a pane already gone by whatever path must not reach
      // `removePane` again — that is what actually threw.
      if (chart.panes().includes(pane)) chart.removePane(pane.paneIndex());
      ownPanesRef.current.delete(ownPaneKey);
    }

    for (const [key, { series, lines }] of levelLinesRef.current) {
      if (activeResults.has(key)) continue;
      for (const priceLine of lines) series.removePriceLine(priceLine);
      levelLinesRef.current.delete(key);
    }

    for (const [key, plugin] of markerPluginsRef.current) {
      if (activeResults.has(key)) continue;
      plugin.detach();
      markerPluginsRef.current.delete(key);
    }

    for (const [key, ray] of rayPrimitivesRef.current) {
      if (activeResults.has(key)) continue;
      seriesRef.current?.detachPrimitive(ray);
      rayPrimitivesRef.current.delete(key);
    }

    for (const [key, zonePrimitive] of zonePrimitivesRef.current) {
      if (activeResults.has(key)) continue;
      seriesRef.current?.detachPrimitive(zonePrimitive);
      zonePrimitivesRef.current.delete(key);
    }

    for (const [key, profile] of timeProfilePrimitivesRef.current) {
      if (activeResults.has(key)) continue;
      seriesRef.current?.detachPrimitive(profile);
      timeProfilePrimitivesRef.current.delete(key);
    }
    // The three refs are the chart the caller owns; their identities never change.
  }, [
    indicatorsState.results,
    indicatorsState.times,
    indicatorsState.selections,
    instanceColors,
    catalogueById,
    chartRef,
    seriesRef,
    colorsRef,
    drawTails,
  ]);

  useEffect(() => {
    if (latestBar) drawTails();
  }, [latestBar, drawTails]);

  const clear = useCallback(() => {
    indicatorSeriesRef.current.clear();
    ownPanesRef.current.clear();
    levelLinesRef.current.clear();
    markerPluginsRef.current.clear();
    rayPrimitivesRef.current.clear();
    zonePrimitivesRef.current.clear();
    timeProfilePrimitivesRef.current.clear();
    tailSourcesRef.current = [];
  }, []);

  return { clear };
}
