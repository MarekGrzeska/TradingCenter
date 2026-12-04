import { fireEvent, screen, waitFor } from "@testing-library/react-native";
import { fakeHttp, renderScreen } from "../../test/render.tsx";
import { ArchivesScreen, asPercent } from "./ArchivesScreen.tsx";

const NEWS = { count: 1, truncated: false, window_from: null, window_to: null, items: [{ source: "s", external_id: "e1", title: "Fed utrzymał stopy", publisher: "Reuters", published_at: "2026-12-04T09:00:00Z", first_seen_at: "2026-12-04T09:01:00Z", kept_at: null, url: null }] };
const http = (extra = {}) => fakeHttp({ "/polymarket/events": [{ id: 1, title: "Fed w grudniu", markets: [{ id: 1, label: "decyzja", question: "q", outcomes: [{ name: "Tak", price: 0.82 }, { name: "Nie", price: 0.18 }] }] }], "/social/news?hours=24&limit=100": NEWS, "PUT /social/news/keep": {}, ...extra });

describe("ArchivesScreen", () => {
  it("shows Polymarket prices as percentages", async () => {
    await renderScreen(<ArchivesScreen />, { workbench: http() });

    expect(await screen.findByText("Fed w grudniu")).toBeTruthy();
    expect(screen.getByText(/Tak 82%/)).toBeTruthy();
    expect(asPercent(null)).toBe("—");
  });

  it("offers an admin the one write — keeping a headline — and sends it", async () => {
    const wb = http();
    await renderScreen(<ArchivesScreen />, { workbench: wb, me: { roles: ["admin"], person: "p" } });
    await fireEvent.press(await screen.findByRole("tab", { name: "News" }));

    await fireEvent.press(await screen.findByRole("button", { name: "Zachowaj" }));

    await waitFor(() => expect(wb.calls.some((c) => c.method === "PUT" && c.path === "/social/news/keep")).toBe(true));
  });

  it("offers a viewer no write at all", async () => {
    await renderScreen(<ArchivesScreen />, { workbench: http(), me: { roles: ["viewer"], person: "p" } });
    await fireEvent.press(await screen.findByRole("tab", { name: "News" }));
    await screen.findByText("Fed utrzymał stopy");

    expect(screen.queryByRole("button", { name: "Zachowaj" })).toBeNull();
  });
});
