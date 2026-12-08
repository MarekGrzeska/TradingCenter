// The little Markdown the agent writes, as data the screen lays out. The one link is to an artifact: any other address stays
// text, because the conversation reads strangers' words (spec ios-artifacts).

export type Inline = { text: string; style?: "bold" | "italic" | "code" } | { text: string; style: "link"; href: string };
export type Block =
  | { kind: "paragraph"; inline: Inline[] }
  | { kind: "heading"; level: number; inline: Inline[] }
  | { kind: "item"; marker: string; inline: Inline[] }
  | { kind: "code"; text: string };

const ARTIFACT = "tradingcenter://artifacts/\\d+";
const INLINE = new RegExp(
  `(\\[[^\\]\\n]+\\]\\(${ARTIFACT}\\)|${ARTIFACT}(?![\\w/])|\\*\\*[^*\\n]+\\*\\*|\`[^\`\\n]+\`|\\*[^*\\n]+\\*|_[^_\\n]+_)`,
  "g",
);
const TITLED = new RegExp(`^\\[([^\\]\\n]+)\\]\\((${ARTIFACT})\\)$`);
const BARE = new RegExp(`^${ARTIFACT}$`);

/** Bold or italic around an artifact link keeps the link tappable; the words beside it keep the style. */
function styled(inner: string, style: "bold" | "italic"): Inline[] {
  if (!inner.includes("tradingcenter://artifacts/")) return [{ text: inner, style }];
  return parseInline(inner).map((run) => (run.style === undefined ? { text: run.text, style } : run));
}

export function parseInline(text: string): Inline[] {
  const out: Inline[] = [];
  let last = 0;
  for (const match of text.matchAll(INLINE)) {
    const token = match[0];
    if (match.index > last) out.push({ text: text.slice(last, match.index) });
    const titled = TITLED.exec(token);
    if (titled !== null) out.push({ text: titled[1] ?? "", style: "link", href: titled[2] ?? "" });
    else if (token.startsWith("tradingcenter://")) out.push({ text: token, style: "link", href: token });
    else if (token.startsWith("**")) out.push(...styled(token.slice(2, -2), "bold"));
    else if (token.startsWith("`") && BARE.test(token.slice(1, -1))) out.push({ text: token.slice(1, -1), style: "link", href: token.slice(1, -1) });
    else if (token.startsWith("`")) out.push({ text: token.slice(1, -1), style: "code" });
    else out.push(...styled(token.slice(1, -1), "italic"));
    last = match.index + token.length;
  }
  if (last < text.length) out.push({ text: text.slice(last) });
  return out;
}

export function parseMarkdown(source: string): Block[] {
  const blocks: Block[] = [];
  const lines = source.replace(/\r\n/g, "\n").split("\n");
  let paragraph: string[] = [];
  const flush = () => {
    if (paragraph.length > 0) blocks.push({ kind: "paragraph", inline: parseInline(paragraph.join(" ")) });
    paragraph = [];
  };

  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i] ?? "";
    if (line.trimStart().startsWith("```")) {
      flush();
      const code: string[] = [];
      i += 1;
      // An unclosed fence runs to the end: a reply cut off mid-block still shows what it had.
      while (i < lines.length && !(lines[i] ?? "").trimStart().startsWith("```")) {
        code.push(lines[i] ?? "");
        i += 1;
      }
      blocks.push({ kind: "code", text: code.join("\n") });
      continue;
    }
    const heading = /^(#{1,6})\s+(.*)$/.exec(line);
    const item = /^\s*([-*•]|\d+[.)])\s+(.*)$/.exec(line);
    if (heading) {
      flush();
      blocks.push({ kind: "heading", level: (heading[1] ?? "#").length, inline: parseInline(heading[2] ?? "") });
    } else if (item) {
      flush();
      blocks.push({ kind: "item", marker: /\d/.test(item[1] ?? "") ? (item[1] ?? "") : "•", inline: parseInline(item[2] ?? "") });
    } else if (line.trim() === "") {
      flush();
    } else {
      paragraph.push(line.trim());
    }
  }
  flush();
  return blocks;
}
