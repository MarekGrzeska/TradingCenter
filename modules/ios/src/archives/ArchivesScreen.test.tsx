import { fireEvent, screen, waitFor } from "@testing-library/react-native";
import { fakeHttp, renderScreen } from "../../test/render.tsx";
import { ArchivesScreen } from "./ArchivesScreen.tsx";
import { openFire } from "./fireTarget.ts";

const NEWS = { count: 1, truncated: false, window_from: null, window_to: null, items: [{ source: "s", external_id: "e1", title: "Fed utrzymał stopy", publisher: "Reuters", published_at: "2026-12-04T09:00:00Z", first_seen_at: "2026-12-04T09:01:00Z", kept_at: null, url: null }] };
const EVENT = { id: 1, provider_event_id: "fed-dec", title: "Fed w grudniu", url: "https://polymarket.com/event/fed-dec", group: "Fed", collection: { state: "collecting", last_sample_at: null, reason: null }, markets: [{ id: 1, label: "decyzja", question: "q", neg_risk: false, resolved_outcome: null, outcomes: [{ id: 11, name: "Tak", price: 0.82, price_at: "2026-12-04T09:59:00Z" }, { id: 12, name: "Nie", price: 0.18, price_at: "2026-12-04T09:59:00Z" }] }] };
const GROUPS = [{ id: 5, name: "Fed", event_count: 1 }, { id: 6, name: "Wybory", event_count: 0 }];
const http = (extra = {}) => fakeHttp({ "/polymarket/events": [EVENT], "/polymarket/groups": GROUPS, "/social/news?hours=24&limit=100": NEWS, "PUT /social/news/keep": {}, ...extra });

describe("ArchivesScreen", () => {
  it("shows the observed event under its group, and its markets with prices as percentages when the card is opened", async () => {
    await renderScreen(<ArchivesScreen />, { workbench: http({ "/polymarket/events/fed-dec/changes": { outcomes: [] } }) });

    expect(await screen.findByText("Fed w grudniu")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Grupa Wybory" })).toBeTruthy();
    expect(screen.getByText("82%")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Fed w grudniu" }));
    expect(await screen.findByText("18%")).toBeTruthy();
  });

  it("lets an admin file an event under another group and remove it, each as one write", async () => {
    const wb = http({ "/polymarket/events/fed-dec/changes": { outcomes: [] }, "PUT /polymarket/events/1/group": null, "DELETE /polymarket/events/fed-dec": null });
    await renderScreen(<ArchivesScreen />, { workbench: wb, me: { roles: ["admin"], person: "p" } });
    await fireEvent.press(await screen.findByRole("button", { name: "Fed w grudniu" }));
    await fireEvent.press(await screen.findByRole("button", { name: "Przenieś do grupy" }));
    await fireEvent.press(await screen.findByRole("button", { name: "Wybory" }));
    await fireEvent.press(screen.getByRole("button", { name: "Przenieś" }));
    await waitFor(() => expect(wb.calls.some((c) => c.method === "PUT" && c.path === "/polymarket/events/1/group")).toBe(true));

    // The trash can is on the closed card; only the sheet's own button is called "Usuń".
    await fireEvent.press(await screen.findByRole("button", { name: "Usuń Fed w grudniu" }));
    await fireEvent.press(await screen.findByRole("button", { name: "Usuń" }));
    await waitFor(() => expect(wb.calls.some((c) => c.method === "DELETE" && c.path === "/polymarket/events/fed-dec")).toBe(true));
  });

  it("renames a group and deletes another, moving its events, from the list of groups", async () => {
    const wb = http({ "PATCH /polymarket/groups/6": { id: 6, name: "Wybory USA", event_count: 0 }, "DELETE /polymarket/groups/5?move_events_to=6": null });
    await renderScreen(<ArchivesScreen />, { workbench: wb, me: { roles: ["admin"], person: "p" } });
    await fireEvent.press(await screen.findByRole("button", { name: "Grupy" }));

    await fireEvent.press(await screen.findByRole("button", { name: "Zmień nazwę Wybory" }));
    await fireEvent.changeText(screen.getByLabelText("Nazwa grupy"), "Wybory USA");
    await fireEvent.press(screen.getByRole("button", { name: "Zapisz" }));
    await waitFor(() => expect(wb.calls.some((c) => c.method === "PATCH" && c.path === "/polymarket/groups/6")).toBe(true));

    await fireEvent.press(await screen.findByRole("button", { name: "Grupy" }));
    await fireEvent.press(await screen.findByRole("button", { name: "Usuń grupę Fed" }));
    await fireEvent.press(await screen.findByRole("button", { name: "Wybory" }));
    await fireEvent.press(screen.getByRole("button", { name: "Usuń grupę" }));
    await waitFor(() => expect(wb.calls.some((c) => c.method === "DELETE" && c.path === "/polymarket/groups/5?move_events_to=6")).toBe(true));
  });

  it("offers a viewer no way to track, move or remove", async () => {
    await renderScreen(<ArchivesScreen />, { workbench: http({ "/polymarket/events/fed-dec/changes": { outcomes: [] } }), me: { roles: ["viewer"], person: "p" } });
    await fireEvent.press(await screen.findByRole("button", { name: "Fed w grudniu" }));

    expect(screen.queryByRole("button", { name: "Śledź wydarzenie" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Przenieś do grupy" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Usuń/ })).toBeNull();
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

describe("Alerty", () => {
  const summary = (id: number, rule_name: string, at = "2026-12-04T09:30:00Z") => ({ id, at, rule_id: 1, rule_name, excerpt: `${rule_name}: początek`, state: "delivered", push_state: null, automation_state: null });
  const FILM = { id: 7, at: "2026-12-03T18:00:00Z", rule_id: null, rule_name: "Nowy film", state: "delivered", reason: null, text: "Całe streszczenie filmu, akapit po akapicie.", push_state: "delivered", push_reason: null, automation_state: null, automation_run_id: null, automation_reason: null, target: "tradingcenter://chart/US100?interval=MINUTE_5" };
  const alerts = (extra = {}) => http({ "/alerts/fires": { items: [summary(9, "US100 nad 21000"), summary(7, "Nowy film", "2026-12-03T18:00:00Z")], next: 7 }, "/alerts/fires?before=7": { items: [summary(3, "Złoto pod 2600", "2026-12-01T08:00:00Z")], next: null }, "/alerts/fires/7": FILM, ...extra });

  it("lists every rule's fires, reads older ones at the end of the list, and opens one whole with the way to its chart", async () => {
    const navigate = jest.fn();
    (globalThis as { navigate?: unknown }).navigate = navigate;
    const wb = alerts();
    await renderScreen(<ArchivesScreen />, { workbench: wb });
    await fireEvent.press(await screen.findByRole("tab", { name: "Alerty" }));

    expect(await screen.findByText("US100 nad 21000")).toBeTruthy();
    await fireEvent.scroll(screen.getByLabelText("Lista alertów"), { nativeEvent: { layoutMeasurement: { height: 800 }, contentOffset: { y: 400 }, contentSize: { height: 1000 } } });
    expect(await screen.findByText("Złoto pod 2600")).toBeTruthy();

    await fireEvent.press(screen.getByRole("button", { name: "Nowy film" }));
    expect(await screen.findByText("Całe streszczenie filmu, akapit po akapicie.")).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Pokaż na wykresie" }));
    expect(navigate).toHaveBeenCalledWith("/market");
  });

  it("opens the fire a push asked for, and says when the list could not be read", async () => {
    openFire(7);
    await renderScreen(<ArchivesScreen />, { workbench: alerts({ "/alerts/fires": new Error("offline") }) });

    expect(await screen.findByText("Całe streszczenie filmu, akapit po akapicie.")).toBeTruthy();
    expect(screen.queryByText("US100 nad 21000")).toBeNull();
  });

  it("has no Alerty for a viewer", async () => {
    await renderScreen(<ArchivesScreen />, { workbench: http(), me: { roles: ["viewer"], person: "p" } });
    await screen.findByText("Fed w grudniu");

    expect(screen.queryByRole("tab", { name: "Alerty" })).toBeNull();
  });
});
