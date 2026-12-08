// Agent: the conversation with the workbench's agent — the turn as it streams, the tools it called, earlier conversations, the
// model or Claude Code on the server — and "show on chart" on a reply that set the chart.
import { Ionicons } from "@expo/vector-icons";
import { useCallback, useEffect, useMemo, useState } from "react";
import { FlatList, KeyboardAvoidingView, Platform, Pressable, Text, TextInput, View } from "react-native";
import { useIsFocused, useRouter } from "expo-router";
import { useApp } from "../app-context.tsx";
import { Sheet } from "../chart/Sheets.tsx";
import { Button, Loading, Page } from "../components/ui.tsx";
import { colors, radius, space, type } from "../theme.ts";
import { createAgentApi, type AgentMessage } from "./api.ts";
import { openAddress } from "../push/open.ts";
import { Markdown } from "./Markdown.tsx";
import type { AgentToolCall } from "./toolCall.ts";
import { useConversation } from "./useConversation.ts";
import { useVoiceMessage } from "./useVoiceMessage.ts";
import { clock, MAX_SECONDS } from "./voice.ts";

/** The tools whose effect is on the chart; a reply that ran one successfully offers to show it. */
const CHART_TOOLS = new Set(["set_chart", "draw_on_chart"]);
export const setsChart = (calls: AgentToolCall[]): boolean => calls.some((c) => CHART_TOOLS.has(c.name) && c.outcome === "ok");

function ToolCallChip({ call }: { call: AgentToolCall }) {
  const [open, setOpen] = useState(false);
  const tone = call.outcome === "ok" ? colors.up : call.outcome === "refused" || call.outcome === "unavailable" ? colors.down : colors.warn;
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={`${call.name}: ${call.outcome}`} onPress={() => setOpen(!open)} style={{ backgroundColor: colors.surface2, borderRadius: radius.small, padding: space.s, borderLeftWidth: 3, borderLeftColor: tone }}>
      <Text style={{ ...type.small, color: colors.text, fontWeight: "600" }}>{call.name}</Text>
      {open ? <Text selectable style={{ ...type.small, color: colors.muted }}>{call.resultText.slice(0, 1200)}</Text> : null}
    </Pressable>
  );
}

function Bubble({ message, onShow, onLink }: { message: AgentMessage; onShow(): void; onLink(href: string): void }) {
  const mine = message.role === "operator";
  return (
    <View style={{ alignSelf: mine ? "flex-end" : "flex-start", maxWidth: "92%", gap: space.s }}>
      <View style={{ backgroundColor: mine ? colors.accent : colors.surface, borderRadius: radius.card, padding: space.m }}>
        <Markdown text={message.content} color={mine ? colors.onAccent : colors.text} onLink={mine ? undefined : onLink} />
        {message.stopped ? <Text style={{ ...type.small, color: colors.muted }}>zatrzymana</Text> : message.incomplete ? <Text style={{ ...type.small, color: colors.warn }}>nie dokończona</Text> : null}
      </View>
      {message.toolCalls.map((call) => <ToolCallChip key={`${call.roundIndex}-${call.position}`} call={call} />)}
      {setsChart(message.toolCalls) ? <Button label="Pokaż na wykresie" tone="plain" onPress={onShow} /> : null}
    </View>
  );
}

export function AgentScreen() {
  const { workbench } = useApp();
  const api = useMemo(() => createAgentApi(workbench), [workbench]);
  const chat = useConversation(api);
  const voice = useVoiceMessage(api.transcribe, chat.send);
  const router = useRouter();
  const openFromReply = useCallback((href: string) => openAddress(href, (path) => router.navigate(path)), [router]);
  const [draft, setDraft] = useState("");
  const [view, setView] = useState<"list" | "chat">("list");
  const [sheet, setSheet] = useState<"models" | null>(null);
  const running = chat.streaming !== null;
  const claudeCode = chat.models.find((m) => m.engine === "claude_code");
  const focused = useIsFocused();
  const { refresh } = chat;

  // The terminal and the pocket start conversations too: the list is read again whenever it comes on screen.
  useEffect(() => {
    if (focused && view === "list") refresh();
  }, [focused, view, refresh]);

  if (chat.loading) return <Loading />;

  const send = () => {
    const text = draft.trim();
    if (text === "" || running) return;
    setDraft("");
    chat.send(text);
  };

  if (view === "list") {
    return (
      <Page style={{ padding: 0, gap: 0 }}>
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", padding: space.l }}>
          <Text style={{ ...type.title, color: colors.text }}>Rozmowy</Text>
          <Button label="Nowa rozmowa" onPress={() => { chat.startNew(); setView("chat"); }} />
        </View>
        {chat.error === null ? null : (
          <Pressable onPress={chat.dismissError} accessibilityRole="alert" accessibilityLabel={chat.error}>
            <Text style={{ ...type.small, color: colors.down, paddingHorizontal: space.l }}>{chat.error}</Text>
          </Pressable>
        )}
        <FlatList
          data={chat.sessions}
          keyExtractor={(s) => String(s.id)}
          refreshing={false}
          onRefresh={refresh}
          contentContainerStyle={{ padding: space.l, gap: space.s }}
          ListEmptyComponent={<Text style={{ ...type.body, color: colors.muted }}>Brak rozmów — zacznij pierwszą.</Text>}
          renderItem={({ item }) => (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={item.title ?? `Rozmowa ${item.id}`}
              onPress={() => { chat.open(item.id); setView("chat"); }}
              style={{ backgroundColor: colors.surface, borderRadius: radius.card, padding: space.l, minHeight: 44, gap: space.xs }}
            >
              <Text style={{ ...type.heading, color: colors.text }} numberOfLines={1}>{item.title ?? `Rozmowa ${item.id}`}</Text>
              <Text style={{ ...type.small, color: colors.muted }}>
                <Text style={{ color: item.engine === "claude_code" ? colors.accent : colors.muted }}>{item.engine === "claude_code" ? "Claude Code" : "API"}</Text>
                {" · "}
                {item.lastActiveAt.toLocaleString("pl-PL", { dateStyle: "medium", timeStyle: "short" })}
              </Text>
            </Pressable>
          )}
        />
      </Page>
    );
  }

  return (
    <Page style={{ padding: 0, gap: 0 }}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: space.s, padding: space.l }}>
        <Pressable accessibilityRole="button" accessibilityLabel="Wróć do rozmów" onPress={() => setView("list")} style={{ minHeight: 44, minWidth: 32, justifyContent: "center" }}>
          <Text style={{ ...type.heading, color: colors.accent }}>‹</Text>
        </Pressable>
        <Text numberOfLines={1} style={{ ...type.heading, color: colors.text, flex: 1 }}>{chat.sessions.find((s) => s.id === chat.sessionId)?.title ?? "Nowa rozmowa"}</Text>
      </View>

      <FlatList
        style={{ flex: 1 }}
        contentContainerStyle={{ padding: space.l, gap: space.m }}
        data={chat.messages}
        keyExtractor={(m) => String(m.id)}
        renderItem={({ item }) => <Bubble message={item} onShow={() => router.navigate("/market")} onLink={openFromReply} />}
        ListFooterComponent={
          chat.streaming === null ? undefined : (
            <View style={{ alignSelf: "flex-start", maxWidth: "92%", gap: space.s }}>
              {chat.catchingUp ? <Text style={{ ...type.small, color: colors.muted }}>Odpowiedź dopisuje się na serwerze…</Text> : null}
              {chat.engine === "claude_code" && chat.streaming.text === "" ? <Text style={{ ...type.small, color: colors.muted }}>Claude Code pracuje…</Text> : null}
              {chat.streaming.text === "" ? null : (
                <View style={{ backgroundColor: colors.surface, borderRadius: radius.card, padding: space.m }}>
                  <Markdown text={chat.streaming.text} onLink={openFromReply} />
                </View>
              )}
              {chat.streaming.toolCalls.map((call) => <ToolCallChip key={`${call.roundIndex}-${call.position}`} call={call} />)}
            </View>
          )
        }
      />

      {chat.error === null ? null : (
        <Pressable onPress={chat.dismissError} accessibilityRole="alert" accessibilityLabel={chat.error}>
          <Text style={{ ...type.small, color: colors.down, paddingHorizontal: space.l }}>{chat.error}</Text>
        </Pressable>
      )}
      <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined}>
        {claudeCode === undefined ? null : (
          <View accessibilityRole="radiogroup" accessibilityLabel="Agent" style={{ flexDirection: "row", gap: space.xs, marginHorizontal: space.l, padding: 2, backgroundColor: colors.surface2, borderRadius: radius.small }}>
            {(["api", "claude_code"] as const).map((engine) => (
              <Pressable
                key={engine}
                accessibilityRole="radio"
                accessibilityLabel={engine === "api" ? "API" : "Claude Code"}
                accessibilityState={{ checked: chat.engine === engine, disabled: running || (chat.engineLocked && chat.engine !== engine) }}
                disabled={running || (chat.engineLocked && chat.engine !== engine)}
                onPress={() => chat.engine !== engine && chat.chooseEngine(engine)}
                style={{ flex: 1, minHeight: 32, justifyContent: "center", alignItems: "center", borderRadius: radius.small, backgroundColor: chat.engine === engine ? colors.accent : "transparent" }}
              >
                <Text style={{ ...type.small, color: chat.engine === engine ? colors.onAccent : chat.engineLocked ? colors.muted : colors.text }}>{engine === "api" ? "API" : "Claude Code"}</Text>
              </Pressable>
            ))}
          </View>
        )}
        {claudeCode !== undefined && chat.engineLocked ? (
          <Text style={{ ...type.small, color: colors.muted, paddingHorizontal: space.l, paddingTop: space.s }}>Ta rozmowa zostaje w swoim trybie — zacznij nową, żeby przełączyć.</Text>
        ) : null}
        {chat.engine === "claude_code" && claudeCode !== undefined ? (
          <Text accessibilityRole="text" style={{ ...type.small, color: claudeCode.available ? colors.muted : colors.down, paddingHorizontal: space.l, paddingTop: space.s }}>
            {claudeCode.available ? "Claude Code na serwerze · połączony · jedna sesja, wspólna z Telegramem" : "Claude Code na serwerze nie jest połączony"}
          </Text>
        ) : (
          <Pressable accessibilityRole="button" accessibilityLabel="Model" onPress={() => setSheet("models")} style={{ minHeight: 36, justifyContent: "center", paddingHorizontal: space.l }}>
            <Text style={{ ...type.small, color: colors.accent }}>{chat.models.find((m) => m.id === chat.modelId)?.displayName ?? "model"} ▴</Text>
          </Pressable>
        )}
        {voice.problem === null ? null : <Text accessibilityRole="alert" style={{ ...type.small, color: colors.down, paddingHorizontal: space.l }}>{voice.problem}</Text>}
        {voice.phase === "idle" ? (
          <View style={{ flexDirection: "row", gap: space.s, padding: space.m, alignItems: "flex-end" }}>
            <TextInput
              accessibilityLabel="Wiadomość"
              placeholder="Napisz do agenta"
              placeholderTextColor={colors.muted}
              multiline
              value={draft}
              onChangeText={setDraft}
              style={{ flex: 1, backgroundColor: colors.surface2, color: colors.text, borderRadius: radius.card, paddingHorizontal: space.l, paddingVertical: space.m, maxHeight: 120, fontSize: 16 }}
            />
            {running ? (
              <Button label="Stop" tone="danger" onPress={chat.stop} />
            ) : draft.trim() === "" ? (
              <Pressable accessibilityRole="button" accessibilityLabel="Nagraj głosówkę" onPress={() => void voice.start()} style={{ minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center", borderRadius: radius.card, backgroundColor: colors.surface2 }}>
                <Ionicons name="mic" size={22} color={colors.accent} />
              </Pressable>
            ) : (
              <Button label="Wyślij" onPress={send} />
            )}
          </View>
        ) : (
          <View style={{ flexDirection: "row", gap: space.s, padding: space.m, alignItems: "center" }}>
            <View accessibilityLabel={voice.phase === "recording" ? "Nagrywanie" : "Przepisuję"} style={{ flex: 1, flexDirection: "row", gap: space.s, alignItems: "center", backgroundColor: colors.surface2, borderRadius: radius.card, paddingHorizontal: space.l, minHeight: 44 }}>
              {voice.phase === "recording" ? (
                <>
                  <View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: colors.down }} />
                  <Text style={{ ...type.body, color: colors.text, fontVariant: ["tabular-nums"] }}>{clock(voice.seconds)}</Text>
                  <Text style={{ ...type.small, color: colors.muted }}>/ {clock(MAX_SECONDS)}</Text>
                </>
              ) : (
                <Text style={{ ...type.body, color: colors.muted }}>Przepisuję…</Text>
              )}
            </View>
            {voice.phase === "recording" ? (
              <>
                <Button label="Anuluj" tone="plain" onPress={() => void voice.cancel()} />
                <Button label="Wyślij" onPress={() => void voice.send()} />
              </>
            ) : null}
          </View>
        )}
      </KeyboardAvoidingView>

      {sheet === "models" ? (
        <Sheet title="Model" onClose={() => setSheet(null)}>
          {chat.models.filter((m) => m.engine === "api").map((m) => (
            <Pressable key={m.id} accessibilityRole="button" accessibilityLabel={m.displayName} onPress={() => { chat.chooseModel(m.id); setSheet(null); }} style={{ padding: space.m, minHeight: 44 }}>
              <Text style={{ ...type.body, color: m.id === chat.modelId ? colors.accent : colors.text }}>{m.displayName}</Text>
            </Pressable>
          ))}
        </Sheet>
      ) : null}
    </Page>
  );
}
