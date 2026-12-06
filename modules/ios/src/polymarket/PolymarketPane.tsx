// Polymarket as the pocket shows it — group chips, a card per event, its markets and windows when opened — and for an admin
// the same management: track, file under a group, remove, rename or delete a group. A viewer reads.
import { Ionicons } from "@expo/vector-icons";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useIsFocused } from "expo-router";
import { useEffect, useMemo, useState } from "react";
import { Linking, Pressable, RefreshControl, ScrollView, Text, View } from "react-native";
import { classify, type Http } from "../api/http.ts";
import { Button, Loading, Problem } from "../components/ui.tsx";
import { deviceStorage, type KeyValue } from "../storage.ts";
import { colors, radius, space, type } from "../theme.ts";
import { createPolymarketApi, type OutcomeChanges, type PolymarketApi } from "./api.ts";
import { bandColor, formatAge, formatChange, formatProbability, groupKeys, isStale, labelFor, leadingOutcome, marketsForDisplay, moveFilter, parseFilters, sections, type Market, type TrackedEvent, type WindowName } from "./model.ts";
import { GroupsSheet, MoveSheet, RemoveSheet, TrackSheet } from "./Sheets.tsx";

/** The archive samples once a minute; asking more often redraws the same numbers. */
export const POLL_MS = 60_000;
const FILTERS_KEY = "polymarket.groupFilters.v1";
/** Four of the five windows the archive computes: five minutes of a prediction market is noise nobody acts on. */
const SHOWN: WindowName[] = ["1h", "4h", "24h", "7d"];
const STATE_TONE = { collecting: colors.up, stalled: colors.warn, resolved: colors.muted } as const;
const STATE_LABEL = { collecting: "zbiera", stalled: "stoi", resolved: "rozstrzygnięte" } as const;

type Sheet = { kind: "track" } | { kind: "groups" } | { kind: "move"; event: TrackedEvent } | { kind: "remove"; event: TrackedEvent } | null;

function Bar({ price, compact }: { price: number | null; compact?: boolean }) {
  const fill = bandColor(price);
  return (
    <View accessibilityLabel={formatProbability(price)} style={{ flex: 1, height: compact ? 6 : 8, borderRadius: 4, backgroundColor: colors.surface2, overflow: "hidden" }}>
      {fill === null || price === null ? null : <View style={{ width: `${Math.round(Math.max(0, Math.min(1, price)) * 100)}%`, height: "100%", backgroundColor: fill }} />}
    </View>
  );
}

function Windows({ changes }: { changes: OutcomeChanges | undefined }) {
  return (
    <View style={{ flexDirection: "row", gap: space.m }}>
      {SHOWN.map((name) => {
        const found = changes?.windows.find((w) => w.window === name);
        const change = found?.change ?? null;
        return (
          <View key={name} accessibilityLabel={found?.unavailable ?? undefined}>
            <Text style={{ ...type.kicker, color: colors.muted }}>{name}</Text>
            <Text style={{ ...type.small, color: change === null ? colors.muted : change > 0 ? colors.up : change < 0 ? colors.down : colors.muted }}>{changes === undefined ? "·" : formatChange(change)}</Text>
          </View>
        );
      })}
    </View>
  );
}

function MarketRow({ market, changes, now }: { market: Market; changes: OutcomeChanges | undefined; now: Date }) {
  const leading = leadingOutcome(market);
  return (
    <View style={{ gap: space.s, paddingTop: space.m, borderTopWidth: 1, borderTopColor: colors.line }}>
      <View style={{ flexDirection: "row", justifyContent: "space-between", gap: space.s }}>
        <Text style={{ ...type.body, color: colors.text, flex: 1 }}>{market.label ?? market.question}</Text>
        {market.resolvedOutcome === null ? null : <Text style={{ ...type.small, color: colors.muted }}>{market.resolvedOutcome}</Text>}
      </View>
      {market.outcomes.map((o) => (
        <View key={o.id} style={{ flexDirection: "row", alignItems: "center", gap: space.s }}>
          <Text style={{ ...type.small, color: colors.muted, width: 64 }} numberOfLines={1}>{o.name}</Text>
          <Bar price={o.price} compact />
          <Text style={{ ...type.small, color: colors.text, width: 40, textAlign: "right" }}>{formatProbability(o.price)}</Text>
        </View>
      ))}
      <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-end" }}>
        <Windows changes={leading === undefined ? undefined : changes} />
        {leading === undefined ? null : <Text style={{ ...type.small, color: isStale(leading.priceAt, now) ? colors.warn : colors.muted }}>{formatAge(leading.priceAt, now)}</Text>}
      </View>
    </View>
  );
}

function EventCard({ api, event, now, poll, onMove, onRemove }: { api: PolymarketApi; event: TrackedEvent; now: Date; poll: number | false; onMove?(): void; onRemove?(): void }) {
  const [open, setOpen] = useState(false);
  const markets = useMemo(() => marketsForDisplay(event.markets), [event.markets]);
  const headline = markets[0];
  const headlineOutcome = headline === undefined ? undefined : leadingOutcome(headline);
  // Windows are a query per outcome: asked for only while the card is open, and re-read with the archive.
  const changes = useQuery({ queryKey: ["polymarket", "changes", event.providerEventId], queryFn: ({ signal }) => api.changes(event.providerEventId, signal), enabled: open, refetchInterval: poll });
  const byOutcome = useMemo(() => new Map((changes.data ?? []).map((c) => [c.outcomeId, c])), [changes.data]);
  return (
    <View style={{ backgroundColor: colors.surface, borderRadius: radius.card, padding: space.l, gap: space.m }}>
      <View style={{ flexDirection: "row", alignItems: "flex-start", gap: space.s }}>
        <Pressable accessibilityRole="button" accessibilityLabel={event.title} accessibilityState={{ expanded: open }} onPress={() => setOpen(!open)} style={{ gap: space.xs, flex: 1 }}>
          <Text style={{ ...type.heading, color: colors.text }}>{event.title}</Text>
          <Text style={{ ...type.small, color: colors.muted }}>
            <Text style={{ color: STATE_TONE[event.collection.state] }}>{STATE_LABEL[event.collection.state]}</Text>
            {event.group === null ? "" : ` · ${event.group}`}
            {` · ${event.markets.length} ${event.markets.length === 1 ? "rynek" : "rynków"}`}
          </Text>
        </Pressable>
        {/* On the card itself, not behind the opening: the operator prunes the list by scanning it. */}
        {onRemove === undefined ? null : (
          <Pressable accessibilityRole="button" accessibilityLabel={`Usuń ${event.title}`} onPress={onRemove} hitSlop={8} style={{ minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" }}>
            <Ionicons name="trash-outline" size={22} color={colors.down} />
          </Pressable>
        )}
      </View>
      {headline === undefined || headlineOutcome === undefined ? null : (
        <View style={{ gap: space.xs }}>
          <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
            <Text style={{ ...type.body, color: colors.text }}>{headline.label ?? headlineOutcome.name}</Text>
            <Text style={{ ...type.heading, color: colors.text }}>{formatProbability(headlineOutcome.price)}</Text>
          </View>
          <View style={{ flexDirection: "row" }}><Bar price={headlineOutcome.price} /></View>
        </View>
      )}
      {event.collection.state === "stalled" && event.collection.reason !== null ? <Text style={{ ...type.small, color: colors.warn }}>{event.collection.reason}</Text> : null}
      {!open ? null : (
        <>
          {markets.map((m) => <MarketRow key={m.id} market={m} changes={byOutcome.get(leadingOutcome(m)?.id ?? -1)} now={now} />)}
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: space.s }}>
            <Button label="Otwórz na polymarket.com" tone="plain" onPress={() => void Linking.openURL(event.url)} />
            {onMove === undefined ? null : <Button label="Przenieś do grupy" tone="plain" onPress={onMove} />}
          </View>
        </>
      )}
    </View>
  );
}

export function PolymarketPane({ http, writable, storage = deviceStorage, now = () => new Date() }: { http: Http; writable: boolean; storage?: KeyValue; now?(): Date }) {
  const api = useMemo(() => createPolymarketApi(http), [http]);
  const client = useQueryClient();
  // Tabs stay mounted: a tab nobody looks at reads nothing.
  const poll = useIsFocused() ? POLL_MS : false;
  const events = useQuery({ queryKey: ["polymarket", http.base, "events"], queryFn: ({ signal }) => api.events(signal), refetchInterval: poll });
  const groups = useQuery({ queryKey: ["polymarket", http.base, "groups"], queryFn: ({ signal }) => api.groups(signal), refetchInterval: poll });
  const [enabled, setEnabled] = useState<Record<string, boolean>>({});
  const [loaded, setLoaded] = useState(false);
  const [sheet, setSheet] = useState<Sheet>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    void storage.get(FILTERS_KEY).then((raw) => {
      if (!live) return;
      setEnabled(parseFilters(raw));
      setLoaded(true);
    });
    return () => { live = false; };
  }, [storage]);

  const remember = (next: Record<string, boolean>) => {
    setEnabled(next);
    void storage.set(FILTERS_KEY, JSON.stringify(next));
  };
  const toggle = (key: string) => remember({ ...enabled, [key]: enabled[key] === false });

  const list = events.data ?? [];
  const known = groups.data ?? [];
  const keys = useMemo(() => groupKeys(list, known.map((g) => g.name)), [list, known]);
  const visible = useMemo(() => sections(list, enabled), [list, enabled]);

  if (events.data === undefined) {
    if (events.isError) return <Problem kind={classify(events.error)} onRetry={() => void events.refetch()} />;
    return <Loading />;
  }
  if (!loaded) return <Loading />;

  const changed = (message: string, renamed?: { from: string; to: string | null }) => {
    if (renamed !== undefined) remember(moveFilter(enabled, renamed.from, renamed.to));
    setSheet(null);
    setNotice(message);
    void client.invalidateQueries({ queryKey: ["polymarket"] });
  };
  const at = now();
  const refreshing = events.isRefetching || groups.isRefetching;
  const refresh = () => void Promise.all([events.refetch(), groups.refetch()]);

  return (
    <View style={{ flex: 1 }}>
      <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingHorizontal: space.l, gap: space.s }}>
        <Pressable accessibilityRole="button" accessibilityLabel="Odśwież" onPress={refresh} style={{ minHeight: 44, justifyContent: "center", flex: 1 }}>
          <Text style={{ ...type.small, color: colors.muted }}>{refreshing ? "czytam…" : `zaktualizowano ${formatAge(new Date(events.dataUpdatedAt), at)}`}</Text>
        </Pressable>
        {writable && known.length > 0 ? <Button label="Grupy" tone="plain" onPress={() => setSheet({ kind: "groups" })} /> : null}
        {writable ? <Button label="Śledź wydarzenie" onPress={() => setSheet({ kind: "track" })} /> : null}
      </View>
      {keys.length === 0 ? null : (
        <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ flexGrow: 0 }} contentContainerStyle={{ gap: space.s, padding: space.l, alignItems: "center" }}>
          {keys.map((key) => {
            const on = enabled[key] !== false;
            return (
              <Pressable key={key} accessibilityRole="button" accessibilityLabel={`Grupa ${labelFor(key)}`} accessibilityState={{ selected: on }} onPress={() => toggle(key)} style={{ paddingHorizontal: space.m, minHeight: 36, justifyContent: "center", borderRadius: radius.chip, backgroundColor: on ? colors.accent : colors.surface2 }}>
                <Text style={{ ...type.small, fontWeight: "600", color: on ? colors.onAccent : colors.muted }}>{labelFor(key)}</Text>
              </Pressable>
            );
          })}
        </ScrollView>
      )}
      <ScrollView refreshControl={<RefreshControl refreshing={refreshing} onRefresh={refresh} tintColor={colors.accent} />} contentContainerStyle={{ padding: space.l, gap: space.m }}>
        {notice === null ? null : <Text accessibilityRole="alert" onPress={() => setNotice(null)} style={{ ...type.small, color: colors.accent }}>{notice}</Text>}
        {events.isError ? <Text accessibilityRole="alert" style={{ ...type.small, color: colors.warn }}>Odczyt się nie udał — ceny z poprzedniego odczytu.</Text> : null}
        {list.length === 0 ? <Text style={{ ...type.body, color: colors.muted }}>Nic nie jest obserwowane. Śledź wydarzenie, żeby zacząć zbierać jego ceny.</Text> : visible.length === 0 ? <Text style={{ ...type.body, color: colors.muted }}>Wszystkie grupy są wyłączone.</Text> : null}
        {visible.map((section) => (
          <View key={section.key} style={{ gap: space.s }}>
            <Text accessibilityRole="header" style={{ ...type.kicker, color: colors.muted }}>{section.label}</Text>
            {section.events.map((event) => (
              <EventCard key={event.providerEventId} api={api} event={event} now={at} poll={poll} onMove={writable ? () => setSheet({ kind: "move", event }) : undefined} onRemove={writable ? () => setSheet({ kind: "remove", event }) : undefined} />
            ))}
          </View>
        ))}
      </ScrollView>
      {sheet?.kind === "track" ? <TrackSheet api={api} groups={known.map((g) => g.name)} onClose={() => setSheet(null)} onDone={changed} /> : null}
      {sheet?.kind === "groups" ? <GroupsSheet api={api} groups={known} onClose={() => setSheet(null)} onDone={changed} /> : null}
      {sheet?.kind === "move" ? <MoveSheet api={api} event={sheet.event} groups={known} onClose={() => setSheet(null)} onDone={changed} /> : null}
      {sheet?.kind === "remove" ? <RemoveSheet api={api} event={sheet.event} onClose={() => setSheet(null)} onDone={changed} /> : null}
    </View>
  );
}
