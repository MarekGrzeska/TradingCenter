import { parseMarkdown } from "./markdown.ts";

describe("markdown", () => {
  it("lays out headings, lists, bold, code and a fenced block", () => {
    const blocks = parseMarkdown("# Tytuł\n\nTo jest **ważne** i `kod`.\n\n- jeden\n- dwa\n1. trzy\n\n```\nx = 1\n```");

    expect(blocks.map((b) => b.kind)).toEqual(["heading", "paragraph", "item", "item", "item", "code"]);
    expect(blocks[1]).toMatchObject({ inline: [{ text: "To jest " }, { text: "ważne", style: "bold" }, { text: " i " }, { text: "kod", style: "code" }, { text: "." }] });
    expect(blocks[5]).toEqual({ kind: "code", text: "x = 1" });
  });

  it("shows what a cut-off reply had, even an unclosed code block", () => {
    expect(parseMarkdown("```\nabc")).toEqual([{ kind: "code", text: "abc" }]);
  });

  it("leaves what it does not know as plain text", () => {
    expect(parseMarkdown("| a | b |")).toEqual([{ kind: "paragraph", inline: [{ text: "| a | b |" }] }]);
  });
});
