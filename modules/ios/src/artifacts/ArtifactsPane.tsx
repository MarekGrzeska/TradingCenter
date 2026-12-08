// Artefakty: what runs and the operator's agent saved, newest first, and one of them read on the whole screen. Reading only —
// the phone neither writes nor deletes an artifact. An HTML body is shown with JavaScript off and nothing fetched (preview.ts).
import { Ionicons } from "@expo/vector-icons";
import { type ComponentType, useEffect, useState } from "react";
import { Linking, Modal, Pressable, ScrollView, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { WebView, type WebViewProps } from "react-native-webview";
import { Markdown } from "../agent/Markdown.tsx";
import { ApiError, classify, type Http } from "../api/http.ts";
import { Reading, Row, useRead } from "../components/lists.tsx";
import { Body, Card, Loading, Problem } from "../components/ui.tsx";
import type { components as Automations } from "../data/contract.automations.generated.ts";
import { dayAndClock } from "../signals/format.ts";
import { colors, space, type } from "../theme.ts";
import { previewDocument, previewMayLoad } from "./preview.ts";

type Page = Automations["schemas"]["ArtifactsOut"];
type Artifact = Automations["schemas"]["ArtifactOut"];
type Opened = Automations["schemas"]["ArtifactBodyOut"];

const Web = WebView as unknown as ComponentType<WebViewProps>;
const LIST = "/automations/artifacts?limit=50";
const notFound = (error: unknown) => error instanceof ApiError && error.status === 404;

function Preview({ http, id, onClose, onGone }: { http: Http; id: number; onClose(): void; onGone(): void }) {
  const opened = useRead<Opened>(http, `/automations/artifacts/${id}`);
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
            </View>
            {opened.data.artifact.kind === "html" ? (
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

/** `wanted`: an artifact a push asked for; opened once, then handed back with `onOpened`. */
export function ArtifactsPane({ http, wanted = null, onOpened }: { http: Http; wanted?: number | null; onOpened?(): void }) {
  const list = useRead<Page>(http, LIST);
  const [open, setOpen] = useState<number | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (wanted === null) return;
    setNotice(null);
    setOpen(wanted);
    onOpened?.();
  }, [wanted, onOpened]);

  if (list.data === undefined && notFound(list.error)) {
    return (
      <View style={{ padding: space.l }}>
        <Card>
          <Body>Pakiet automatyzacji nie jest zamontowany na serwerze, więc nie ma artefaktów do pokazania.</Body>
        </Card>
      </View>
    );
  }
  return (
    <>
      <Reading query={list}>
        {(page) => (
          <>
            {notice === null ? null : <Text accessibilityRole="alert" style={{ ...type.body, color: colors.warn }}>{notice}</Text>}
            {page.artifacts.length === 0 ? <Text style={{ ...type.body, color: colors.muted }}>Nie ma jeszcze artefaktów. Zapisuje je bieg automatyzacji albo agent operatora.</Text> : null}
            {page.artifacts.map((a) => (
              <Row key={a.id} title={a.title} meta={meta(a)} onPress={() => { setNotice(null); setOpen(a.id); }} />
            ))}
          </>
        )}
      </Reading>
      {open === null ? null : (
        <Preview
          http={http}
          id={open}
          onClose={() => setOpen(null)}
          onGone={() => {
            setOpen(null);
            setNotice("Tego artefaktu już nie ma — został usunięty.");
            void list.refetch();
          }}
        />
      )}
    </>
  );
}
