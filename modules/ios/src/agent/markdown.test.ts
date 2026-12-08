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

  it("makes a link of an artifact's address only, bare or titled, and leaves every other address as text", () => {
    const [block] = parseMarkdown("Analiza: [PSV 8.12](tradingcenter://artifacts/42), też tradingcenter://artifacts/7. Źródło: https://comparic.pl/x i [tu](https://evil.example).");

    const links = block?.kind === "paragraph" ? block.inline.filter((r) => r.style === "link") : [];
    expect(links).toEqual([
      { text: "PSV 8.12", style: "link", href: "tradingcenter://artifacts/42" },
      { text: "tradingcenter://artifacts/7", style: "link", href: "tradingcenter://artifacts/7" },
    ]);
    expect(block).toMatchObject({ inline: expect.arrayContaining([{ text: ". Źródło: https://comparic.pl/x i [tu](https://evil.example)." }]) });
    expect(parseMarkdown("tradingcenter://artifacts/7/../x")).toEqual([{ kind: "paragraph", inline: [{ text: "tradingcenter://artifacts/7/../x" }] }]);
  });

  it("keeps an artifact link tappable in bold, in italics and as code, and the words beside it styled", () => {
    const [block] = parseMarkdown("**Analiza: [PSV](tradingcenter://artifacts/42)** i `tradingcenter://artifacts/7` i `kod`");

    expect(block).toMatchObject({
      inline: [
        { text: "Analiza: ", style: "bold" },
        { text: "PSV", style: "link", href: "tradingcenter://artifacts/42" },
        { text: " i " },
        { text: "tradingcenter://artifacts/7", style: "link", href: "tradingcenter://artifacts/7" },
        { text: " i " },
        { text: "kod", style: "code" },
      ],
    });
  });

  it("leaves what it does not know as plain text", () => {
    expect(parseMarkdown("| a | b |")).toEqual([{ kind: "paragraph", inline: [{ text: "| a | b |" }] }]);
  });
});
