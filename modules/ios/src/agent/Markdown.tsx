import { Text, View } from "react-native";
import { colors, radius, space, type } from "../theme.ts";
import { parseMarkdown, type Inline } from "./markdown.ts";

function Runs({ inline, color }: { inline: Inline[]; color: string }) {
  return (
    <Text style={{ ...type.body, color }}>
      {inline.map((run, i) => (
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
      ))}
    </Text>
  );
}

export function Markdown({ text, color = colors.text }: { text: string; color?: string }) {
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
              <View style={{ flex: 1 }}><Runs inline={block.inline} color={color} /></View>
            </View>
          );
        }
        return <Runs key={i} inline={block.inline} color={color} />;
      })}
    </View>
  );
}
