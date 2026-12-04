// The few building blocks every screen shares: the page, a card, a button, the loading and error states.
import type { ReactNode } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View, type ViewStyle } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { colors, MIN_TOUCH, radius, space, type } from "../theme.ts";
import { t } from "../strings.ts";

export function Page({ children, style }: { children: ReactNode; style?: ViewStyle }) {
  return <SafeAreaView edges={["top", "left", "right"]} style={[styles.page, style]}>{children}</SafeAreaView>;
}

export function Heading({ children }: { children: ReactNode }) {
  return <Text accessibilityRole="header" style={styles.title}>{children}</Text>;
}

export function Body({ children, muted }: { children: ReactNode; muted?: boolean }) {
  return <Text style={[styles.body, muted ? { color: colors.muted } : null]}>{children}</Text>;
}

export function Card({ children, style }: { children: ReactNode; style?: ViewStyle }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

export function Button({ label, onPress, disabled, tone = "accent" }: { label: string; onPress(): void; disabled?: boolean; tone?: "accent" | "plain" | "danger" }) {
  const background = tone === "accent" ? colors.accent : tone === "danger" ? colors.down : colors.surface2;
  const color = tone === "plain" ? colors.text : colors.onAccent;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: Boolean(disabled) }}
      disabled={disabled}
      onPress={onPress}
      style={[styles.button, { backgroundColor: background, opacity: disabled ? 0.45 : 1 }]}
    >
      <Text style={{ color, fontWeight: "600", fontSize: 16 }}>{label}</Text>
    </Pressable>
  );
}

export function Loading() {
  return (
    <View style={[styles.page, styles.center]} accessibilityLabel={t.loading}>
      <ActivityIndicator color={colors.accent} />
    </View>
  );
}

/** A failed source, told in the app's three kinds: out of reach, a session that is over, a refusal. */
export function Problem({ kind, onRetry }: { kind: "session" | "unreachable" | "refused" | "unknown"; onRetry?(): void }) {
  return (
    <Card>
      <Body>{t.source[kind]}</Body>
      {onRetry !== undefined && kind !== "session" ? <Button label={t.retry} tone="plain" onPress={onRetry} /> : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: colors.bg, padding: space.l, gap: space.m },
  center: { alignItems: "center", justifyContent: "center" },
  title: { ...type.title, color: colors.text },
  body: { ...type.body, color: colors.text },
  card: { backgroundColor: colors.surface, borderRadius: radius.card, padding: space.l, gap: space.s },
  button: { minHeight: MIN_TOUCH, borderRadius: radius.small, alignItems: "center", justifyContent: "center", paddingHorizontal: space.l },
});
