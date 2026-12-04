// The little Markdown the agent writes — headings, lists, fenced code, bold, italic, inline code — as data the screen lays
// out. Anything else is plain text: a table or a link stays readable as written, and nothing is ever executed or fetched.

export type Inline = { text: string; style?: "bold" | "italic" | "code" };
export type Block =
  | { kind: "paragraph"; inline: Inline[] }
  | { kind: "heading"; level: number; inline: Inline[] }
  | { kind: "item"; marker: string; inline: Inline[] }
  | { kind: "code"; text: string };

const INLINE = /(\*\*[^*\n]+\*\*|`[^`\n]+`|\*[^*\n]+\*|_[^_\n]+_)/g;

export function parseInline(text: string): Inline[] {
  const out: Inline[] = [];
  let last = 0;
  for (const match of text.matchAll(INLINE)) {
    const token = match[0];
    if (match.index > last) out.push({ text: text.slice(last, match.index) });
    if (token.startsWith("**")) out.push({ text: token.slice(2, -2), style: "bold" });
    else if (token.startsWith("`")) out.push({ text: token.slice(1, -1), style: "code" });
    else out.push({ text: token.slice(1, -1), style: "italic" });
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
