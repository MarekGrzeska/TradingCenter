// Artefakty, searched and narrowed by the package rather than on the page already fetched (spec ios-artifacts). An HTML
// body is shown with JavaScript off and nothing fetched (preview.ts).
import { Ionicons } from "@expo/vector-icons";
import { useQueryClient } from "@tanstack/react-query";
import { type ComponentType, useEffect, useState } from "react";
import { Linking, Modal, Pressable, ScrollView, Text, TextInput, View } from "react-native";
import { authenticateWithDevice, type Authenticate, guardedWrite, WriteBlocked } from "../access/guard.ts";
import { SafeAreaView } from "react-native-safe-area-context";
import { WebView, type WebViewProps } from "react-native-webview";
import { Markdown } from "../agent/Markdown.tsx";
import { ApiError, classify, type Http } from "../api/http.ts";
import { Reading, Row, Segmented, SwipeRow, useRead } from "../components/lists.tsx";
import { Body, Card, Loading, Problem } from "../components/ui.tsx";
import { MAX_QUERY } from "./limits.ts";
import type { components as Automations } from "../data/contract.automations.generated.ts";
import { isNetworkError, writeErrorText } from "../query.ts";
import { dayAndClock } from "../signals/format.ts";
import { colors, radius, space, type } from "../theme.ts";
import { previewDocument, previewMayLoad } from "./preview.ts";
import { Questions } from "../automations/Questions.tsx";

type Page = Automations["schemas"]["ArtifactsOut"];
type Artifact = Automations["schemas"]["ArtifactOut"];
type Opened = Automations["schemas"]["ArtifactBodyOut"];
type Collections = Automations["schemas"]["CollectionsOut"];
type AutomationList = Automations["schemas"]["AutomationsOut"];
type Order = "newest" | "oldest";

export interface Filters {
  q: string;
  collection: string | null;
  automation: string | null;
  order: Order;
}

export const NO_FILTERS: Filters = { q: "", collection: null, automation: null, order: "newest" };

const Web = WebView as unknown as ComponentType<WebViewProps>;

/** The list's address: nothing but the page size when nothing is chosen. */
export function listPath(f: Filters): string {
  const params = new URLSearchParams({ limit: "50" });
  if (f.q.trim()) params.set("q", f.q.trim());
  if (f.collection) params.set("collection", f.collection);
  if (f.automation) params.set("automation", f.automation);
  if (f.order === "oldest") params.set("order", "oldest");
  return `/automations/artifacts?${params.toString()}`;
}
const notFound = (error: unknown) => error instanceof ApiError && error.status === 404;

export function ArtifactPreview({ http, id, writable = false, onClose, onGone }: { http: Http; id: number; writable?: boolean; onClose(): void; onGone(): void }) {
  const opened = useRead<Opened>(http, `/automations/artifacts/${id}`);
  // The run's questions take the body's place rather than a modal of their own: UIKit refuses a third modal mid-dismissal.
  const [asking, setAsking] = useState(false);
  const gone = opened.data === undefined && notFound(opened.error);
  useEffect(() => {
    if (gone) onGone();
  }, [gone, onGone]);
  const artifact = opened.data?.artifact;
  return (
    <Modal animationType="slide" presentationStyle="fullScreen" onRequestClose={onClose}>
      <SafeAreaView style={{ flex: 1, backgroundColor: colors.bg }}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: space.m, padding: space.l }}>
          <Text accessibilityRole="header" numberOfLines={2} style={{ ...type.heading, color: colors.text, flex: 1 }}>{artifact?.title ?? "Artefakt"}</Text>
          <Pressable accessibilityRole="button" accessibilityLabel="Zamknij" onPress={onClose} hitSlop={12}>
            <Ionicons name="close" size={26} color={colors.text} />
          </Pressable>
        </View>
        {opened.data === undefined ? (
          opened.isError && !gone ? <Problem kind={classify(opened.error)} onRetry={() => void opened.refetch()} /> : <Loading />
        ) : (
          <View style={{ flex: 1, gap: space.s }}>
            <View style={{ paddingHorizontal: space.l, gap: space.xs }}>
              <Text style={{ ...type.small, color: colors.muted }}>{meta(opened.data.artifact)}</Text>
              {opened.data.artifact.summary ? <Text style={{ ...type.body, color: colors.muted }}>{opened.data.artifact.summary}</Text> : null}
              {opened.data.artifact.source_url ? (
                <Text accessibilityRole="link" onPress={() => void Linking.openURL(opened.data!.artifact.source_url as string)} style={{ ...type.small, color: colors.accent }}>Źródło</Text>
              ) : null}
              {opened.data.artifact.run_id === null ? null : (
                <Text accessibilityRole="button" onPress={() => setAsking((was) => !was)} style={{ ...type.small, color: colors.accent }}>
                  {asking ? "Wróć do artefaktu" : `Pytania biegu #${opened.data.artifact.run_id}`}
                </Text>
              )}
            </View>
            {asking && opened.data.artifact.run_id !== null ? (
              <ScrollView contentContainerStyle={{ padding: space.l, gap: space.s }}>
                <Questions http={http} of={{ runId: opened.data.artifact.run_id }} writable={writable} />
              </ScrollView>
            ) : opened.data.artifact.kind === "html" ? (
              <Web
                style={{ flex: 1, backgroundColor: "#fff" }}
                originWhitelist={["about:*"]}
                source={{ html: previewDocument(opened.data.body) }}
                javaScriptEnabled={false}
                allowFileAccess={false}
                allowFileAccessFromFileURLs={false}
                allowUniversalAccessFromFileURLs={false}
                dataDetectorTypes="none"
                setSupportMultipleWindows={false}
                onShouldStartLoadWithRequest={(request: { url: string }) => previewMayLoad(request.url)}
              />
            ) : (
              <ScrollView contentContainerStyle={{ padding: space.l }}>
                <Markdown text={opened.data.body} />
              </ScrollView>
            )}
          </View>
        )}
      </SafeAreaView>
    </Modal>
  );
}

const meta = (a: Artifact) => `${dayAndClock(a.created_at)} · ${a.collection} · ${a.automation ?? a.author}`;

function Chips({ label, all, value, options, onChange }: { label: string; all: string; value: string | null; options: string[]; onChange(value: string | null): void }) {
  if (options.length === 0) return null;
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} accessibilityLabel={label} contentContainerStyle={{ gap: space.s, paddingHorizontal: space.l }}>
      {[null, ...options].map((option) => (
        <Pressable
          key={option ?? ""}
          accessibilityRole="button"
          accessibilityState={{ selected: option === value }}
          accessibilityLabel={option ?? all}
          onPress={() => onChange(option)}
          style={{ paddingHorizontal: space.m, paddingVertical: space.xs, borderRadius: radius.chip, borderWidth: 1, borderColor: option === value ? colors.accent : colors.surface2, backgroundColor: option === value ? colors.surface2 : "transparent" }}
        >
          <Text style={{ ...type.small, color: option === value ? colors.text : colors.muted }}>{option ?? all}</Text>
        </Pressable>
      ))}
    </ScrollView>
  );
}

/** `wanted`: an artifact a push or a link asked for; opened once, then handed back with `onOpened`. `writable`: an admin,
 * offered the delete. */
export function ArtifactsPane({ http, wanted = null, onOpened, writable = false, authenticate = authenticateWithDevice }: { http: Http; wanted?: number | null; onOpened?(): void; writable?: boolean; authenticate?: Authenticate }) {
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [typed, setTyped] = useState("");
  const client = useQueryClient();
  const list = useRead<Page>(http, listPath(filters));
  const collections = useRead<Collections>(http, "/automations/artifact-collections");
  const automations = useRead<AutomationList>(http, "/automations/automations");
  const [open, setOpen] = useState<number | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (wanted === null) return;
    setNotice(null);
    setOpen(wanted);
    onOpened?.();
  }, [wanted, onOpened]);

  const remove = async (artifact: Artifact) => {
    setNotice(null);
    try {
      await guardedWrite({ reason: `Usunąć artefakt „${artifact.title}”?`, offline: list.isError && isNetworkError(list.error), authenticate }, () =>
        http.json<void>(`/automations/artifacts/${artifact.id}`, { method: "DELETE" }),
      );
      setNotice(`Usunięto „${artifact.title}”.`);
      // Every filter and the automation details hold their own page: all of them, not only the one on screen.
      void client.invalidateQueries({ predicate: (q) => q.queryKey[0] === "read" && String(q.queryKey[2]).startsWith("/automations/artifact") });
    } catch (error) {
      setNotice(error instanceof WriteBlocked ? error.message : `Nie usunięto: ${writeErrorText(error)}`);
    }
  };

  if (list.data === undefined && notFound(list.error)) {
    return (
      <View style={{ padding: space.l }}>
        <Card>
          <Body>Pakiet automatyzacji nie jest zamontowany na serwerze, więc nie ma artefaktów do pokazania.</Body>
        </Card>
      </View>
    );
  }
  const chosen = filters.q || filters.collection || filters.automation;
  return (
    <>
      <View style={{ gap: space.s, paddingTop: space.s }}>
        <TextInput
          accessibilityLabel="Szukaj w tytule i streszczeniu"
          placeholder="Szukaj w tytule i streszczeniu"
          placeholderTextColor={colors.muted}
          value={typed}
          onChangeText={(text) => {
            setTyped(text);
            if (text === "") setFilters((f) => ({ ...f, q: "" }));
          }}
          onSubmitEditing={() => setFilters((f) => ({ ...f, q: typed }))}
          returnKeyType="search"
          maxLength={MAX_QUERY}
          clearButtonMode="while-editing"
          style={{ ...type.body, color: colors.text, backgroundColor: colors.surface, borderRadius: radius.small, padding: space.m, marginHorizontal: space.l }}
        />
        <Chips label="Kolekcja" all="Wszystkie kolekcje" value={filters.collection} options={collections.data?.collections.map((c) => c.collection) ?? []} onChange={(collection) => setFilters((f) => ({ ...f, collection }))} />
        <Chips label="Automatyzacja" all="Wszystkie automatyzacje" value={filters.automation} options={automations.data?.automations.map((a) => a.name) ?? []} onChange={(automation) => setFilters((f) => ({ ...f, automation }))} />
      </View>
      <Segmented<Order> fit value={filters.order} onChange={(order) => setFilters((f) => ({ ...f, order }))} options={[{ value: "newest", label: "Od najnowszego" }, { value: "oldest", label: "Od najstarszego" }]} />
      <Reading query={list}>
        {(page) => (
          <>
            {notice === null ? null : <Text accessibilityRole="alert" style={{ ...type.body, color: colors.warn }}>{notice}</Text>}
            {page.artifacts.length === 0 ? (
              <Text style={{ ...type.body, color: colors.muted }}>{chosen ? "Nic nie pasuje do wyszukiwania." : "Nie ma jeszcze artefaktów. Zapisuje je bieg automatyzacji albo agent operatora."}</Text>
            ) : null}
            {page.artifacts.map((a) =>
              writable ? (
                <SwipeRow key={a.id} title={a.title} meta={meta(a)} onPress={() => { setNotice(null); setOpen(a.id); }} actionLabel="Usuń" onAction={() => void remove(a)} />
              ) : (
                <Row key={a.id} title={a.title} meta={meta(a)} onPress={() => { setNotice(null); setOpen(a.id); }} />
              ),
            )}
            {page.next_before !== null || (page.next_after ?? null) !== null ? (
              <Text style={{ ...type.small, color: colors.muted }}>Pokazano pierwsze {page.artifacts.length} — zawęź wyszukiwanie, żeby zobaczyć resztę.</Text>
            ) : null}
          </>
        )}
      </Reading>
      {open === null ? null : <ArtifactPreview http={http} id={open} writable={writable} onClose={() => setOpen(null)} onGone={() => { setOpen(null); setNotice("Tego artefaktu już nie ma — został usunięty."); void list.refetch(); }} />}
    </>
  );
}
