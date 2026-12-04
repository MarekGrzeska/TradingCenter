// The chart page's security rule, asserted on the very document the WebView loads: it may run its own script and nothing
// else, and may fetch nothing (spec ios-chart, "wyspa nie ma dostępu do sieci").
import { ISLAND_HTML } from "./islandHtml.generated.ts";

describe("chart page", () => {
  it("forbids every network request in its Content-Security-Policy", () => {
    const policy = /Content-Security-Policy" content="([^"]+)"/.exec(ISLAND_HTML)?.[1] ?? "";

    expect(policy).toContain("default-src 'none'");
    expect(policy).not.toMatch(/connect-src|https?:|wss?:|\*/);
  });

  it("carries the chart library and the page's script inline, with nothing to load", () => {
    expect(ISLAND_HTML).not.toMatch(/<script[^>]+src=/);
    expect(ISLAND_HTML).not.toMatch(/<link[^>]+href=/);
    expect(ISLAND_HTML).toContain('id="chart"');
  });
});
