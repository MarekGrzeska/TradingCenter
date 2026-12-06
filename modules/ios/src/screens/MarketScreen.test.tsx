import { act, fireEvent, screen, waitFor } from "@testing-library/react-native";
import { fakeHttp, renderScreen } from "../../test/render.tsx";
import type { FromPage } from "../chart/bridge.ts";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { CURSOR_KEY } from "../chart/chartCommand.ts";
import { MarketScreen } from "./MarketScreen.tsx";

jest.mock("../market/useCandleFeed.ts", () => ({ useCandleFeed: () => ({ state: "connected", error: null, loaded: "US100:MINUTE_5" }) }));

const LEVEL = { id: 7, symbol: "US100", label: "R1", color: null, hidden: false, created_at: "2026-12-01T00:00:00Z", updated_at: "2026-12-01T00:00:00Z", geometry: { kind: "level", price: 21000, at: null } };
const PAIRS = [
  { symbol: "US100", resolution: "MINUTE_5" },
  { symbol: "US100", resolution: "HOUR" },
  { symbol: "BTCUSD", resolution: "HOUR" },
];
const CATALOGUE = {
  algorithm_version: 1,
  indicators: [{ id: "ema", name: "EMA", aliases: [], group: "Trend", output: "lines", params: [{ name: "period", type: "int", default: 20, min: 1, max: 500 }], lines: [{ key: "ema", label: "EMA {period}", style: null }], render: { pane: "price", style: "line", scale: "price", autoscale: false, range: null, levels: [] }, warmup_kind: "fixed" }],
};

function workbench(extra: Record<string, unknown> = {}) {
  return fakeHttp({
    "/market/pairs": PAIRS,
    "/drawings?symbol=US100": [LEVEL],
    "/chart?after=0": null,
    "/market/indicators": CATALOGUE,
    "PATCH /drawings/7": { ...LEVEL, geometry: { kind: "level", price: 21100, at: null } },
    "DELETE /drawings/7": null,
    ...extra,
  });
}

const page = () => (globalThis as unknown as { chartPage: { onMessage(e: { nativeEvent: { data: string } }): void } }).chartPage;
const fromPage = async (message: FromPage) => {
  await act(async () => page().onMessage({ nativeEvent: { data: JSON.stringify(message) } }));
};

describe("MarketScreen", () => {
  it("offers only the intervals the archive collects for the instrument", async () => {
    await renderScreen(<MarketScreen />, { workbench: workbench() });

    await fireEvent.press(await screen.findByRole("button", { name: /Interwały: M5/ }));

    expect(await screen.findByRole("button", { name: "H1" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "M15" })).toBeNull();
    await fireEvent.press(screen.getByRole("button", { name: "H1" }));
    expect(await screen.findByRole("button", { name: /Interwały: H1/ })).toBeTruthy();
  });

  it("switches the instrument from the list, filtered by what is typed, to an interval it is collected in", async () => {
    await renderScreen(<MarketScreen />, { workbench: workbench({ "/drawings?symbol=BTCUSD": [] }) });
    await fireEvent.press(await screen.findByRole("button", { name: /Instrumenty: US100/ }));
    await fireEvent.changeText(await screen.findByLabelText("Szukaj instrumentu"), "btc");

    expect(screen.queryByRole("button", { name: "US100" })).toBeNull();
    await fireEvent.press(screen.getByRole("button", { name: "BTCUSD" }));

    expect(await screen.findByRole("button", { name: /Instrumenty: BTCUSD/ })).toBeTruthy();
    expect(await screen.findByRole("button", { name: /Interwały: H1/ })).toBeTruthy();
  });

  it("opens the sheet of a drawing that was tapped, and saves a changed price through the contract", async () => {
    const http = workbench();
    await renderScreen(<MarketScreen />, { workbench: http });
    await waitFor(() => expect(http.calls.some((c) => c.path === "/drawings?symbol=US100")).toBe(true));
    await screen.findByRole("button", { name: /Interwały/ });

    await fromPage({ kind: "tap", drawingId: 7 });
    await fireEvent.changeText(await screen.findByLabelText("Cena"), "21100");
    await fireEvent.press(screen.getByRole("button", { name: "Zapisz" }));

    await waitFor(() => expect(http.calls.some((c) => c.method === "PATCH" && c.path === "/drawings/7")).toBe(true));
  });

  it("refuses a price that is not a number without sending anything", async () => {
    const http = workbench();
    await renderScreen(<MarketScreen />, { workbench: http });
    await screen.findByRole("button", { name: /Interwały/ });
    await fromPage({ kind: "tap", drawingId: 7 });

    await fireEvent.changeText(await screen.findByLabelText("Cena"), "abc");
    await fireEvent.press(screen.getByRole("button", { name: "Zapisz" }));

    expect(await screen.findByText(/to nie jest liczba/)).toBeTruthy();
    expect(http.calls.some((c) => c.method === "PATCH")).toBe(false);
  });

  it("deletes a drawing from its sheet", async () => {
    const http = workbench();
    await renderScreen(<MarketScreen />, { workbench: http });
    await screen.findByRole("button", { name: /Interwały/ });
    await fromPage({ kind: "tap", drawingId: 7 });

    await fireEvent.press(await screen.findByRole("button", { name: "Usuń" }));

    await waitFor(() => expect(http.calls.some((c) => c.method === "DELETE" && c.path === "/drawings/7")).toBe(true));
  });

  it("applies what the agent set the chart to and says so", async () => {
    const command = { sequence: 4, created_at: "2026-12-01T00:00:00Z", symbol: "BTCUSD", resolution: "HOUR", indicators: null, focus: null };
    await renderScreen(<MarketScreen />, { workbench: workbench({ "/chart?after=0": command, "/drawings?symbol=BTCUSD": [] }) });

    expect(await screen.findByText(/Agent ustawił wykres: BTCUSD, HOUR/)).toBeTruthy();
    expect(await screen.findByRole("button", { name: /Instrumenty: BTCUSD/ })).toBeTruthy();
    await waitFor(async () => expect(await AsyncStorage.getItem(CURSOR_KEY)).toBe("4"));
  });

  it("makes no request for the agent's command while its tab is not on screen", async () => {
    (globalThis as { tabFocused?: boolean }).tabFocused = false;
    const http = workbench();
    await renderScreen(<MarketScreen />, { workbench: http });
    (globalThis as { tabFocused?: boolean }).tabFocused = true;

    expect(http.calls.some((c) => c.path.startsWith("/chart"))).toBe(false);
  });
});
