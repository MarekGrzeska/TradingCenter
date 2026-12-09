// Alerty: everything the rules told, newest first, read back page by page (spec ios-alert-inbox). Read only — no write lives
// here; a fire opens whole in a sheet, with the way to the place it points at.
import { Ionicons } from "@expo/vector-icons";
import { useInfiniteQuery } from "@tanstack/react-query";
import { useRouter } from "expo-router";
import { useEffect, useState } from "react";
import { Modal, Pressable, RefreshControl, ScrollView, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { classify, type Http } from "../api/http.ts";
import { useRead } from "../components/lists.tsx";
import { Button, Loading, Problem } from "../components/ui.tsx";
import type { components as Alerts } from "../data/contract.alerts.generated.ts";
import { useApp } from "../app-context.tsx";
import { parsePushLink } from "../push/links.ts";
import { openLink } from "../push/open.ts";
import { clock, dayAndClock, isToday } from "../signals/format.ts";
import { colors, radius, space, type } from "../theme.ts";

type FirePage = Alerts["schemas"]["FirePageOut"];
type Summary = Alerts["schemas"]["FireSummaryOut"];
type Detail = Alerts["schemas"]["FireDetailOut"];

const STATE: Record<Detail["state"], string> = {
  pending: "w drodze",
  delivered: "doręczony",
  refused: "odrzucony",
  abandoned: "porzucony",
  throttled: "zdławiony",
  undeliverable: "nie do doręczenia",
};
const PUSH: Record<NonNullable<Detail["push_state"]>, string> = {
  pending: "w drodze",
  delivered: "doręczony",
  failed: "nieudany",
  undeliverable: "nie do doręczenia",
};
const AUTOMATION: Record<NonNullable<Detail["automation_state"]>, string> = { started: "uruchomiona", refused: "odmówiła" };
// How close to the bottom, in points, a scroll asks for the next page.
const NEAR_END = 400;

const firesPath = (before: number | null) => (before === null ? "/alerts/fires" : `/alerts/fires?before=${before}`);

function FireRow({ fire, now, onPress }: { fire: Summary; now: Date; onPress(): void }) {
  const when = isToday(fire.at, now) ? clock(fire.at) : dayAndClock(fire.at);
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={fire.rule_name} onPress={onPress} style={{ backgroundColor: colors.surface, borderRadius: radius.small, padding: space.m, gap: 2 }}>
      <View style={{ flexDirection: "row", gap: space.s }}>
        <Text numberOfLines={1} style={{ ...type.body, color: colors.text, flex: 1 }}>{fire.rule_name}</Text>
        <Text style={{ ...type.small, color: colors.muted }}>{when}</Text>
      </View>
      <Text numberOfLines={2} style={{ ...type.small, color: colors.muted }}>{fire.excerpt}</Text>
    </Pressable>
  );
}

function Channel({ label, value, reason }: { label: string; value: string; reason?: string | null }) {
  return (
    <Text style={{ ...type.small, color: colors.muted }}>
      {label}: <Text style={{ color: colors.text }}>{value}</Text>
      {reason ? ` — ${reason}` : ""}
    </Text>
  );
}

export function FireSheet({ http, id, onClose }: { http: Http; id: number; onClose(): void }) {
  const router = useRouter();
  const opened = useRead<Detail>(http, `/alerts/fires/${id}`);
  const fire = opened.data;
  const place = fire?.target ? parsePushLink(fire.target) : null;
  const go = () => {
    onClose();
    openLink(place, (path) => router.navigate(path));
  };
  return (
    <Modal animationType="slide" presentationStyle="pageSheet" onRequestClose={onClose}>
      <SafeAreaView style={{ flex: 1, backgroundColor: colors.bg }}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: space.m, padding: space.l }}>
          <Text accessibilityRole="header" numberOfLines={2} style={{ ...type.heading, color: colors.text, flex: 1 }}>{fire?.rule_name ?? "Alert"}</Text>
          <Pressable accessibilityRole="button" accessibilityLabel="Zamknij" onPress={onClose} hitSlop={12}>
            <Ionicons name="close" size={26} color={colors.text} />
          </Pressable>
        </View>
        {fire === undefined ? (
          opened.isError ? <Problem kind={classify(opened.error)} onRetry={() => void opened.refetch()} /> : <Loading />
        ) : (
          <ScrollView contentContainerStyle={{ padding: space.l, paddingTop: 0, gap: space.m }}>
            <View style={{ gap: 2 }}>
              <Text style={{ ...type.small, color: colors.muted }}>{dayAndClock(fire.at)}{fire.rule_id === null ? " · reguła usunięta" : ""}</Text>
              <Channel label="Stan" value={STATE[fire.state]} reason={fire.reason} />
              {fire.push_state ? <Channel label="Push" value={PUSH[fire.push_state]} reason={fire.push_reason} /> : null}
              {fire.automation_state ? (
                <Channel label="Automatyzacja" value={AUTOMATION[fire.automation_state] + (fire.automation_run_id === null || fire.automation_run_id === undefined ? "" : ` (bieg ${fire.automation_run_id})`)} reason={fire.automation_reason} />
              ) : null}
            </View>
            {place === null ? null : <Button label={place.kind === "artifact" ? "Otwórz artefakt" : "Pokaż na wykresie"} onPress={go} />}
            <Text selectable style={{ ...type.body, color: colors.text }}>{fire.text}</Text>
          </ScrollView>
        )}
      </SafeAreaView>
    </Modal>
  );
}

/** `wanted`: a fire a push or an alarm asked for; opened once, then handed back with `onOpened`. */
export function AlertsPane({ http, wanted = null, onOpened }: { http: Http; wanted?: number | null; onOpened?(): void }) {
  const { now } = useApp();
  const [open, setOpen] = useState<number | null>(null);
  const fires = useInfiniteQuery({
    queryKey: ["read", http.base, "/alerts/fires", "pages"],
    queryFn: ({ pageParam, signal }) => http.json<FirePage>(firesPath(pageParam), { signal }),
    initialPageParam: null as number | null,
    getNextPageParam: (last) => last.next,
  });

  useEffect(() => {
    if (wanted === null) return;
    setOpen(wanted);
    onOpened?.();
  }, [wanted, onOpened]);

  const items = fires.data?.pages.flatMap((page) => page.items) ?? [];
  const today = now();
  return (
    <>
      {fires.data === undefined ? (
        fires.isError ? <Problem kind={classify(fires.error)} onRetry={() => void fires.refetch()} /> : <Loading />
      ) : (
        <ScrollView
          accessibilityLabel="Lista alertów"
          refreshControl={<RefreshControl refreshing={fires.isRefetching && !fires.isFetchingNextPage} onRefresh={() => void fires.refetch()} tintColor={colors.accent} />}
          onScroll={({ nativeEvent: { layoutMeasurement, contentOffset, contentSize } }) => {
            if (layoutMeasurement.height + contentOffset.y >= contentSize.height - NEAR_END && fires.hasNextPage && !fires.isFetchingNextPage) void fires.fetchNextPage();
          }}
          scrollEventThrottle={200}
          contentContainerStyle={{ padding: space.l, gap: space.s }}
        >
          {items.length === 0 ? <Text style={{ ...type.body, color: colors.muted }}>Żadna reguła jeszcze nie odpaliła.</Text> : null}
          {items.map((fire) => <FireRow key={fire.id} fire={fire} now={today} onPress={() => setOpen(fire.id)} />)}
          {fires.isFetchingNextPage ? <Loading /> : null}
          {fires.isFetchNextPageError ? <Text accessibilityRole="alert" style={{ ...type.small, color: colors.down }}>Nie wczytano starszych alertów — przewiń jeszcze raz.</Text> : null}
          <View style={{ height: space.xl }} />
        </ScrollView>
      )}
      {open === null ? null : <FireSheet http={http} id={open} onClose={() => setOpen(null)} />}
    </>
  );
}
