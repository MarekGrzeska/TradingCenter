// Rynek: the chart of one instrument with live candles. The spike of change ios-app (M0) is this screen with one
// instrument and one interval; the instrument list, intervals, indicators and drawings arrive with the chart group.
import { useMemo, useRef, useState } from "react";
import { Text, View } from "react-native";
import { useApp } from "../app-context.tsx";
import { IslandChart, type IslandChartHandle } from "../chart/IslandChart.tsx";
import { Page } from "../components/ui.tsx";
import { createMarketApi } from "../market/candles.ts";
import { useCandleFeed } from "../market/useCandleFeed.ts";
import { t } from "../strings.ts";
import { colors, space, type } from "../theme.ts";

export function MarketScreen() {
  const { workbench, config } = useApp();
  const api = useMemo(() => createMarketApi(workbench, config.workbenchUrl.replace(/^http/, "ws")), [workbench, config]);
  const chart = useRef<IslandChartHandle>(null);
  const [channel, setChannel] = useState<IslandChartHandle["channel"] | null>(null);
  const symbol = "US100";
  const feed = useCandleFeed(api, symbol, "MINUTE_5", channel);

  return (
    <Page style={{ padding: 0, gap: 0 }}>
      <View style={{ flexDirection: "row", justifyContent: "space-between", padding: space.l }}>
        <Text style={{ ...type.heading, color: colors.text }}>{symbol} · M5</Text>
        <Text style={{ ...type.small, color: feed.state === "connected" ? colors.up : colors.muted }}>{feed.error ?? t.market[feed.state]}</Text>
      </View>
      <View style={{ flex: 1 }} onLayout={() => setChannel(chart.current?.channel ?? null)}>
        <IslandChart ref={chart} />
      </View>
    </Page>
  );
}
