import { Text, View } from "react-native";
import { colors, radius, space, type } from "../theme.ts";
import { parseMarkdown, type Inline } from "./markdown.ts";

type OnLink = (href: string) => void;

function Runs({ inline, color, onLink }: { inline: Inline[]; color: string; onLink?: OnLink }) {
  return (
    <Text style={{ ...type.body, color }}>
      {inline.map((run, i) =>
        run.style === "link" ? (
          onLink === undefined ? (
            <Text key={i}>{run.text}</Text>
          ) : (
            <Text key={i} accessibilityRole="link" onPress={() => onLink(run.href)} style={{ color: colors.accent, textDecorationLine: "underline" }}>
              {run.text}
            </Text>
          )
        ) : (
        <Text
          key={i}
          style={
            run.style === "bold"
              ? { fontWeight: "700" }
              : run.style === "italic"
                ? { fontStyle: "italic" }
                : run.style === "code"
                  ? { fontFamily: "Menlo", backgroundColor: colors.surface2 }
                  : undefined
          }
        >
          {run.text}
        </Text>
        ),
      )}
    </Text>
  );
}

/** `onLink`: where a tapped artifact link goes; without it the link is shown as text, as every other address is. */
export function Markdown({ text, color = colors.text, onLink }: { text: string; color?: string; onLink?: OnLink }) {
  return (
    <View style={{ gap: space.s }}>
      {parseMarkdown(text).map((block, i) => {
        if (block.kind === "code") {
          return (
            <View key={i} style={{ backgroundColor: colors.bg, borderRadius: radius.small, padding: space.m }}>
              <Text selectable style={{ fontFamily: "Menlo", fontSize: 12, color: colors.text }}>{block.text}</Text>
            </View>
          );
        }
        if (block.kind === "heading") {
          return <Text key={i} accessibilityRole="header" style={{ ...type.heading, color }}>{block.inline.map((r) => r.text).join("")}</Text>;
        }
        if (block.kind === "item") {
          return (
            <View key={i} style={{ flexDirection: "row", gap: space.s, paddingLeft: space.s }}>
              <Text style={{ ...type.body, color: colors.muted }}>{block.marker}</Text>
              <View style={{ flex: 1 }}><Runs inline={block.inline} color={color} onLink={onLink} /></View>
            </View>
          );
        }
        return <Runs key={i} inline={block.inline} color={color} onLink={onLink} />;
      })}
    </View>
  );
}
