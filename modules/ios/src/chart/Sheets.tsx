// The chart's three sheets: instruments (with a search), indicators (from the archive's catalogue) and one drawing
// (its prices or moments, label and note, saved or deleted through the drawings contract).
import { useState, type ReactNode } from "react";
import { FlatList, KeyboardAvoidingView, Modal, Platform, Pressable, ScrollView, Text, TextInput, View } from "react-native";
import { Button } from "../components/ui.tsx";
import type { components } from "../data/contract.agent.generated.ts";
import { defaultParams, newKey, type CatalogueEntry, type Selection } from "../market/indicators.ts";
import { t } from "../strings.ts";
import { colors, radius, space, type } from "../theme.ts";
import { Markdown } from "../agent/Markdown.tsx";
import { editToPatch, momentText, priceFields, timeFields, type Drawing } from "./drawings.ts";

/** `scroll` false for a sheet that holds a list of its own: a list inside a scroller loses its virtualization. */
export function Sheet({ title, onClose, children, scroll = true }: { title: string; onClose(): void; children: ReactNode; scroll?: boolean }) {
  return (
    <Modal transparent animationType="slide" onRequestClose={onClose}>
      {/* Lifted by the keyboard: a sheet is anchored to the bottom, which is exactly where the keyboard opens. */}
      <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : "height"} style={{ flex: 1 }}>
        <Pressable accessibilityLabel={t.chart.cancel} style={{ flex: 1, backgroundColor: "#000a" }} onPress={onClose} />
        <View style={{ backgroundColor: colors.surface, borderTopLeftRadius: radius.card, borderTopRightRadius: radius.card, padding: space.l, maxHeight: "85%", gap: space.m }}>
          <Text accessibilityRole="header" style={{ ...type.heading, color: colors.text }}>{title}</Text>
          {scroll ? <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: space.m }}>{children}</ScrollView> : children}
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const fieldStyle = { backgroundColor: colors.surface2, color: colors.text, borderRadius: radius.small, padding: space.m, fontSize: 16 } as const;

export function InstrumentSheet({ symbols, current, onPick, onClose }: { symbols: string[]; current: string; onPick(symbol: string): void; onClose(): void }) {
  const [query, setQuery] = useState("");
  const shown = symbols.filter((s) => s.toLowerCase().includes(query.trim().toLowerCase()));
  return (
    <Sheet title={t.chart.instruments} onClose={onClose} scroll={false}>
      <TextInput accessibilityLabel={t.chart.search} placeholder={t.chart.search} placeholderTextColor={colors.muted} autoCapitalize="characters" autoCorrect={false} value={query} onChangeText={setQuery} style={fieldStyle} />
      <FlatList
        data={shown}
        keyExtractor={(s) => s}
        keyboardShouldPersistTaps="handled"
        renderItem={({ item }) => (
          <Pressable accessibilityRole="button" accessibilityLabel={item} onPress={() => onPick(item)} style={{ padding: space.m, minHeight: 44 }}>
            <Text style={{ ...type.body, color: item === current ? colors.accent : colors.text, fontWeight: item === current ? "700" : "400" }}>{item}</Text>
          </Pressable>
        )}
      />
    </Sheet>
  );
}

export function IntervalSheet({ intervals, current, label, onPick, onClose }: { intervals: string[]; current: string; label(interval: string): string; onPick(interval: string): void; onClose(): void }) {
  return (
    <Sheet title={t.chart.intervals} onClose={onClose}>
      {intervals.map((item) => (
        <Pressable key={item} accessibilityRole="button" accessibilityLabel={label(item)} onPress={() => onPick(item)} style={{ padding: space.m, minHeight: 44 }}>
          <Text style={{ ...type.body, color: item === current ? colors.accent : colors.text, fontWeight: item === current ? "700" : "400" }}>{label(item)}</Text>
        </Pressable>
      ))}
    </Sheet>
  );
}

export function IndicatorSheet({
  catalogue,
  selections,
  failed,
  onChange,
  onClose,
}: {
  catalogue: CatalogueEntry[];
  selections: Selection[];
  failed: string[];
  onChange(next: Selection[]): void;
  onClose(): void;
}) {
  const [adding, setAdding] = useState(false);
  const [query, setQuery] = useState("");
  const wanted = query.trim().toLowerCase();
  const offered = catalogue.filter((e) => wanted === "" || e.name.toLowerCase().includes(wanted) || e.id.includes(wanted) || e.aliases.some((a) => a.toLowerCase().includes(wanted)));
  const nameOf = (id: string) => catalogue.find((e) => e.id === id)?.name ?? id;

  if (adding) {
    return (
      <Sheet title={t.chart.addIndicator} onClose={() => setAdding(false)} scroll={false}>
        <TextInput accessibilityLabel={t.chart.search} placeholder={t.chart.search} placeholderTextColor={colors.muted} autoCorrect={false} value={query} onChangeText={setQuery} style={fieldStyle} />
        <FlatList
          data={offered}
          keyExtractor={(e) => e.id}
          keyboardShouldPersistTaps="handled"
          renderItem={({ item }) => (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={item.name}
              onPress={() => {
                onChange([...selections, { key: newKey(), id: item.id, params: defaultParams(item), color: null }]);
                setAdding(false);
              }}
              style={{ padding: space.m, minHeight: 44 }}
            >
              <Text style={{ ...type.body, color: colors.text }}>{item.name}</Text>
              <Text style={{ ...type.small, color: colors.muted }}>{item.group}</Text>
            </Pressable>
          )}
        />
      </Sheet>
    );
  }

  return (
    <Sheet title={t.chart.indicators} onClose={onClose} scroll={false}>
      <ScrollView contentContainerStyle={{ gap: space.m }}>
        {selections.length === 0 ? <Text style={{ ...type.body, color: colors.muted }}>{t.chart.noIndicators}</Text> : null}
        {selections.map((selection) => (
          <View key={selection.key} style={{ gap: space.s }}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
              <Text style={{ ...type.body, color: failed.includes(nameOf(selection.id)) ? colors.warn : colors.text, fontWeight: "600" }}>{nameOf(selection.id)}</Text>
              <Pressable accessibilityRole="button" accessibilityLabel={`${t.chart.remove} ${nameOf(selection.id)}`} onPress={() => onChange(selections.filter((s) => s.key !== selection.key))} style={{ padding: space.s }}>
                <Text style={{ color: colors.down }}>{t.chart.remove}</Text>
              </Pressable>
            </View>
            <View style={{ flexDirection: "row", gap: space.s, flexWrap: "wrap" }}>
              {Object.entries(selection.params).map(([name, value]) => (
                <ParamField key={name} name={name} value={value} onCommit={(next) => onChange(selections.map((s) => (s.key === selection.key ? { ...s, params: { ...s.params, [name]: next } } : s)))} />
              ))}
            </View>
          </View>
        ))}
      </ScrollView>
      <Button label={t.chart.addIndicator} onPress={() => setAdding(true)} />
    </Sheet>
  );
}

function ParamField({ name, value, onCommit }: { name: string; value: number; onCommit(next: number): void }) {
  const [text, setText] = useState(String(value));
  return (
    <View style={{ width: 110 }}>
      <Text style={{ ...type.small, color: colors.muted }}>{name}</Text>
      <TextInput
        accessibilityLabel={name}
        keyboardType="decimal-pad"
        value={text}
        onChangeText={setText}
        onEndEditing={() => {
          const n = Number(text.replace(",", "."));
          if (Number.isFinite(n) && n !== value) onCommit(n);
          else setText(String(value));
        }}
        style={fieldStyle}
      />
    </View>
  );
}

export function DrawingSheet({
  drawing,
  onSave,
  onDelete,
  onClose,
}: {
  drawing: Drawing;
  onSave(patch: components["schemas"]["PatchDrawingIn"]): Promise<void>;
  onDelete(): Promise<void>;
  onClose(): void;
}) {
  const fields = priceFields(drawing);
  const moments = timeFields(drawing);
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries([...fields.map((f) => [f.role, String(f.value)]), ...moments.map((f) => [f.role, momentText(f.value)])]),
  );
  const [label, setLabel] = useState(drawing.label ?? "");
  const [note, setNote] = useState(drawing.note ?? "");
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setProblem(null);
    try {
      await action();
      onClose();
    } catch (error) {
      setProblem(error instanceof Error ? error.message : "Nie udało się zapisać");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet title={drawing.label ?? `${drawing.geometry.kind} #${drawing.id}`} onClose={onClose}>
      {drawing.note === null ? null : (
        <View style={{ backgroundColor: colors.surface2, borderRadius: radius.small, padding: space.m }}>
          <Markdown text={drawing.note} />
        </View>
      )}
      {moments.map((field) => (
        <View key={field.role}>
          <Text style={{ ...type.small, color: colors.muted }}>{field.label}</Text>
          <TextInput accessibilityLabel={field.label} placeholder="RRRR-MM-DD GG:MM" value={values[field.role] ?? ""} onChangeText={(v) => setValues({ ...values, [field.role]: v })} style={fieldStyle} />
        </View>
      ))}
      {fields.map((field) => (
        <View key={field.role}>
          <Text style={{ ...type.small, color: colors.muted }}>{field.label}</Text>
          <TextInput accessibilityLabel={field.label} keyboardType="decimal-pad" value={values[field.role] ?? ""} onChangeText={(v) => setValues({ ...values, [field.role]: v })} style={fieldStyle} />
        </View>
      ))}
      <View>
        <Text style={{ ...type.small, color: colors.muted }}>{t.chart.label}</Text>
        <TextInput accessibilityLabel={t.chart.label} value={label} onChangeText={setLabel} style={fieldStyle} />
      </View>
      <View>
        <Text style={{ ...type.small, color: colors.muted }}>{t.chart.note}</Text>
        <TextInput accessibilityLabel={t.chart.note} multiline value={note} onChangeText={setNote} style={{ ...fieldStyle, minHeight: 96, textAlignVertical: "top" }} />
      </View>
      {problem === null ? null : <Text accessibilityRole="alert" style={{ color: colors.down }}>{problem}</Text>}
      <View style={{ flexDirection: "row", gap: space.m }}>
        <View style={{ flex: 1 }}>
          <Button
            label={t.chart.save}
            disabled={busy}
            onPress={() => {
              const edit = editToPatch(drawing, values, label, note);
              if (!edit.ok) return setProblem(edit.reason);
              if (Object.keys(edit.patch).length === 0) return onClose();
              void run(() => onSave(edit.patch));
            }}
          />
        </View>
        <View style={{ flex: 1 }}>
          <Button label={t.chart.remove} tone="danger" disabled={busy} onPress={() => void run(onDelete)} />
        </View>
      </View>
    </Sheet>
  );
}
