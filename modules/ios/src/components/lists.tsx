// What the signals and archive screens share: a segmented switch, a row, and a reading that tells a source out of reach from
// a session that is over (spec ios-app: "źródło niedostępne ≠ wygasła sesja").
import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { type ReactNode } from "react";
import { Pressable, RefreshControl, ScrollView, Text, View } from "react-native";
import { classify, type Http } from "../api/http.ts";
import { cachedAt } from "../query.ts";
import { colors, radius, space, type } from "../theme.ts";
import { Loading, Problem } from "./ui.tsx";

export function Segmented<T extends string>({ value, options, onChange }: { value: T; options: { value: T; label: string }[]; onChange(value: T): void }) {
  return (
    <View accessibilityRole="tablist" style={{ flexDirection: "row", backgroundColor: colors.surface, borderRadius: radius.chip, padding: 3, margin: space.l }}>
      {options.map((o) => (
        <Pressable key={o.value} accessibilityRole="tab" accessibilityLabel={o.label} accessibilityState={{ selected: o.value === value }} onPress={() => onChange(o.value)} style={{ flex: 1, minHeight: 36, alignItems: "center", justifyContent: "center", borderRadius: radius.chip - 3, backgroundColor: o.value === value ? colors.surface2 : "transparent" }}>
          <Text style={{ ...type.small, fontWeight: "600", color: o.value === value ? colors.text : colors.muted }}>{o.label}</Text>
        </Pressable>
      ))}
    </View>
  );
}

export function Row({ title, meta, right, onPress, tone, badge }: { title: string; meta?: string; right?: ReactNode; onPress?(): void; tone?: string; badge?: string | null }) {
  return (
    <Pressable accessibilityRole={onPress ? "button" : undefined} accessibilityLabel={title} disabled={!onPress} onPress={onPress} style={{ flexDirection: "row", alignItems: "center", gap: space.m, backgroundColor: colors.surface, borderRadius: radius.small, padding: space.m, minHeight: 52 }}>
      <View style={{ flex: 1, gap: 2 }}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: space.s }}>
          <Text style={{ ...type.body, color: tone ?? colors.text, flexShrink: 1 }}>{title}</Text>
          {badge ? <Badge label={badge} /> : null}
        </View>
        {meta === undefined ? null : <Text style={{ ...type.small, color: colors.muted }}>{meta}</Text>}
      </View>
      {right}
    </Pressable>
  );
}

export function Badge({ label }: { label: string }) {
  return (
    <Text style={{ ...type.small, color: colors.accent, borderWidth: 1, borderColor: colors.accent, borderRadius: radius.chip, paddingHorizontal: space.s, overflow: "hidden" }}>{label}</Text>
  );
}

export function SectionTitle({ children }: { children: string }) {
  return <Text accessibilityRole="header" style={{ ...type.kicker, color: colors.muted, marginTop: space.m }}>{children}</Text>;
}

/** One GET, with the state the screens tell apart. `enabled` false reads nothing (a tab that is not showing). */
export function useRead<T>(http: Http, path: string | null, key: unknown[] = []): UseQueryResult<T> {
  return useQuery<T>({ queryKey: ["read", http.base, path, ...key], queryFn: ({ signal }) => http.json<T>(path as string, { signal }), enabled: path !== null });
}

/** Loading, the failure in the app's three kinds (with the cached reading shown beneath when there is one), or the content. */
export function Reading<T>({ query, children }: { query: UseQueryResult<T>; children(data: T): ReactNode }) {
  const stale = cachedAt(query);
  if (query.data === undefined) {
    if (query.isError) return <Problem kind={classify(query.error)} onRetry={() => void query.refetch()} />;
    return <Loading />;
  }
  return (
    <ScrollView refreshControl={<RefreshControl refreshing={query.isRefetching} onRefresh={() => void query.refetch()} tintColor={colors.accent} />} contentContainerStyle={{ padding: space.l, gap: space.s }}>
      {stale === null ? null : <Text style={{ ...type.small, color: colors.warn }}>Dane z {new Date(stale).toLocaleTimeString("pl-PL", { hour: "2-digit", minute: "2-digit" })} — brak połączenia</Text>}
      {children(query.data)}
      <View style={{ height: space.xl }} />
    </ScrollView>
  );
}
