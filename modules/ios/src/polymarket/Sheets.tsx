// The four things the operator does to the observation list from the phone, as the pocket does them: track an event, file it
// under a group, remove it, and rename or delete a group, each from its row of the list. Each sheet reports what happened in one sentence.
import { Ionicons } from "@expo/vector-icons";
import { useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { Sheet } from "../chart/Sheets.tsx";
import { Button } from "../components/ui.tsx";
import { writeErrorText } from "../query.ts";
import { colors, radius, space, type } from "../theme.ts";
import type { PolymarketApi } from "./api.ts";
import type { Group, TrackedEvent } from "./model.ts";

const field = { backgroundColor: colors.surface2, color: colors.text, borderRadius: radius.small, padding: space.m, fontSize: 16 } as const;

/** Runs one write; the sheet stays open with the archive's own words when it is refused. */
function useAct(): { busy: boolean; error: string | null; run(work: () => Promise<void>): Promise<void> } {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = async (work: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (cause) {
      setError(writeErrorText(cause));
      setBusy(false);
    }
  };
  return { busy, error, run };
}

const Failure = ({ text }: { text: string | null }) => (text === null ? null : <Text accessibilityRole="alert" style={{ ...type.small, color: colors.down }}>{text}</Text>);
const Explain = ({ children }: { children: string }) => <Text style={{ ...type.body, color: colors.muted }}>{children}</Text>;

/** One option of a pick-one list: the group an event is filed under, or where a deleted group's events go. */
function Choice({ label, on, onPress }: { label: string; on: boolean; onPress(): void }) {
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ selected: on }} onPress={onPress} style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: space.m, borderRadius: radius.small, backgroundColor: on ? colors.surface2 : "transparent" }}>
      <Text style={{ ...type.body, color: on ? colors.accent : colors.text, fontWeight: on ? "700" : "400" }}>{label}</Text>
    </Pressable>
  );
}

export function TrackSheet({ api, groups, onClose, onDone }: { api: PolymarketApi; groups: string[]; onClose(): void; onDone(notice: string): void }) {
  const [reference, setReference] = useState("");
  const [group, setGroup] = useState("");
  const { busy, error, run } = useAct();
  const submit = () =>
    run(async () => {
      if (reference.trim() === "") throw new Error("Wklej adres wydarzenia z polymarket.com albo jego slug.");
      const result = await api.track(reference.trim(), group.trim() || undefined);
      onDone(result.alreadyTracked ? `${result.title} już jest obserwowane — nic nie zebrano drugi raz.` : `${result.title} jest obserwowane. Pierwsze ceny pojawią się w ciągu minuty.`);
    });
  return (
    <Sheet title="Śledź wydarzenie" onClose={onClose}>
      <TextInput accessibilityLabel="Adres lub slug wydarzenia" placeholder="https://polymarket.com/event/…" placeholderTextColor={colors.muted} autoCapitalize="none" autoCorrect={false} value={reference} onChangeText={setReference} editable={!busy} style={field} />
      <TextInput accessibilityLabel="Grupa" placeholder="Grupa (opcjonalnie, powstaje, jeśli jej nie ma)" placeholderTextColor={colors.muted} autoCorrect={false} value={group} onChangeText={setGroup} editable={!busy} style={field} />
      {groups.length === 0 ? null : (
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: space.s }}>
          {groups.map((name) => <Choice key={name} label={name} on={group === name} onPress={() => setGroup(name)} />)}
        </View>
      )}
      <Failure text={error} />
      <Button label={busy ? "Dodaję…" : "Śledź"} disabled={busy} onPress={() => void submit()} />
    </Sheet>
  );
}

export function MoveSheet({ api, event, groups, onClose, onDone }: { api: PolymarketApi; event: TrackedEvent; groups: Group[]; onClose(): void; onDone(notice: string): void }) {
  const [choice, setChoice] = useState<number | null>(groups.find((g) => g.name === event.group)?.id ?? null);
  const { busy, error, run } = useAct();
  const move = () =>
    run(async () => {
      const target = groups.find((g) => g.id === choice);
      await api.assign(event.id, target?.id ?? null);
      onDone(target === undefined ? `${event.title} jest bez grupy.` : `${event.title} jest w grupie „${target.name}”.`);
    });
  return (
    <Sheet title="Przenieś do grupy" onClose={onClose}>
      <Explain>{`${event.title} zostaje obserwowane z całą historią; zmienia się tylko grupa.`}</Explain>
      <Choice label="Bez grupy" on={choice === null} onPress={() => setChoice(null)} />
      {groups.map((g) => <Choice key={g.id} label={g.name} on={choice === g.id} onPress={() => setChoice(g.id)} />)}
      <Failure text={error} />
      <Button label={busy ? "Przenoszę…" : "Przenieś"} disabled={busy} onPress={() => void move()} />
    </Sheet>
  );
}

export function RemoveSheet({ api, event, onClose, onDone }: { api: PolymarketApi; event: TrackedEvent; onClose(): void; onDone(notice: string): void }) {
  const { busy, error, run } = useAct();
  const remove = () =>
    run(async () => {
      await api.remove(event.providerEventId);
      onDone(`${event.title} i zebrana historia zniknęły.`);
    });
  return (
    <Sheet title="Usuń obserwację" onClose={onClose}>
      <Explain>{`${event.title} znika z listy razem z każdą zebraną ceną. Nie można wstrzymać zbierania zamiast tego i nic tu nie przywróci historii.`}</Explain>
      <Failure text={error} />
      <Button label={busy ? "Usuwam…" : "Usuń"} tone="danger" disabled={busy} onPress={() => void remove()} />
      <Button label="Anuluj" tone="plain" disabled={busy} onPress={onClose} />
    </Sheet>
  );
}

type GroupMode = { kind: "rename" | "delete"; group: Group } | null;

/** The groups, each with its two acts on the row: renamed in place of the list, deleted after saying where its events go. */
/** `renamed` says what became of a group's name — a new one, or none — so the chip filter, keyed by name, can follow. */
type GroupDone = (notice: string, renamed: { from: string; to: string | null }) => void;

export function GroupsSheet({ api, groups, onClose, onDone }: { api: PolymarketApi; groups: Group[]; onClose(): void; onDone: GroupDone }) {
  const [mode, setMode] = useState<GroupMode>(null);
  if (mode?.kind === "rename") return <RenameGroup api={api} group={mode.group} onBack={() => setMode(null)} onDone={onDone} />;
  if (mode?.kind === "delete") return <DeleteGroup api={api} group={mode.group} others={groups.filter((g) => g.id !== mode.group.id)} onBack={() => setMode(null)} onDone={onDone} />;
  return (
    <Sheet title="Grupy" onClose={onClose}>
      {groups.map((g) => (
        <View key={g.id} style={{ minHeight: 48, flexDirection: "row", alignItems: "center", paddingLeft: space.m }}>
          <Text style={{ ...type.body, color: colors.text, fontWeight: "600", flex: 1 }} numberOfLines={1}>{g.name}</Text>
          <Text style={{ ...type.small, color: colors.muted, marginRight: space.s }}>{g.eventCount}</Text>
          <Pressable accessibilityRole="button" accessibilityLabel={`Zmień nazwę ${g.name}`} onPress={() => setMode({ kind: "rename", group: g })} hitSlop={4} style={{ width: 44, height: 44, alignItems: "center", justifyContent: "center" }}>
            <Ionicons name="pencil" size={20} color={colors.accent} />
          </Pressable>
          <Pressable accessibilityRole="button" accessibilityLabel={`Usuń grupę ${g.name}`} onPress={() => setMode({ kind: "delete", group: g })} hitSlop={4} style={{ width: 44, height: 44, alignItems: "center", justifyContent: "center" }}>
            <Ionicons name="trash-outline" size={20} color={colors.down} />
          </Pressable>
        </View>
      ))}
      <Button label="Zamknij" tone="plain" onPress={onClose} />
    </Sheet>
  );
}

function RenameGroup({ api, group, onBack, onDone }: { api: PolymarketApi; group: Group; onBack(): void; onDone: GroupDone }) {
  const [name, setName] = useState(group.name);
  const { busy, error, run } = useAct();
  const rename = () =>
    run(async () => {
      const renamed = await api.rename(group.id, name.trim());
      onDone(`„${group.name}” nazywa się teraz „${renamed.name}”.`, { from: group.name, to: renamed.name });
    });
  return (
    <Sheet title={`Zmień nazwę „${group.name}”`} onClose={onBack}>
      <TextInput accessibilityLabel="Nazwa grupy" autoFocus autoCorrect={false} value={name} onChangeText={setName} editable={!busy} style={field} />
      <Failure text={error} />
      <Button label={busy ? "Zapisuję…" : "Zapisz"} disabled={busy || name.trim() === "" || name.trim() === group.name} onPress={() => void rename()} />
      <Button label="Wróć" tone="plain" disabled={busy} onPress={onBack} />
    </Sheet>
  );
}

function DeleteGroup({ api, group, others, onBack, onDone }: { api: PolymarketApi; group: Group; others: Group[]; onBack(): void; onDone: GroupDone }) {
  const [moveTo, setMoveTo] = useState<number | null>(null);
  const { busy, error, run } = useAct();
  const remove = () =>
    run(async () => {
      const target = others.find((o) => o.id === moveTo);
      // A target gone since the list was read would turn a merge into a plain delete without a word.
      if (moveTo !== null && target === undefined) throw new Error("Grupa wybrana dla jej wydarzeń już nie istnieje. Wybierz jeszcze raz.");
      await api.deleteGroup(group.id, target?.id);
      onDone(target === undefined ? `„${group.name}” zniknęła. Jej wydarzenia są dalej obserwowane, bez grupy.` : `„${group.name}” połączona z „${target.name}”. Nic zebranego nie ruszono.`, { from: group.name, to: null });
    });
  return (
    <Sheet title={`Usuń grupę „${group.name}”`} onClose={onBack}>
      <Explain>{`Usunięcie grupy zostawia jej wydarzenia (${group.eventCount}) obserwowane z każdą zebraną ceną.`}</Explain>
      {group.eventCount > 0 && others.length > 0 ? (
        <>
          <Text style={{ ...type.kicker, color: colors.muted }}>Przenieś jej wydarzenia do</Text>
          <Choice label="Bez grupy" on={moveTo === null} onPress={() => setMoveTo(null)} />
          {others.map((o) => <Choice key={o.id} label={o.name} on={moveTo === o.id} onPress={() => setMoveTo(o.id)} />)}
        </>
      ) : null}
      <Failure text={error} />
      <Button label={busy ? "Usuwam…" : "Usuń grupę"} tone="danger" disabled={busy} onPress={() => void remove()} />
      <Button label="Wróć" tone="plain" disabled={busy} onPress={onBack} />
    </Sheet>
  );
}
