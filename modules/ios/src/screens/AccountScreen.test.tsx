import { fireEvent, screen, waitFor } from "@testing-library/react-native";
import { fakeHttp, renderScreen } from "../../test/render.tsx";
import { pollWhile, POLL_MS } from "../accounts/useAccounts.ts";
import { AccountScreen } from "./AccountScreen.tsx";

// Jest runs in node; the app's tsconfig carries no node types on purpose.
declare const require: (id: string) => any;
declare const __dirname: string;
const { readFileSync } = require("node:fs");
const { join } = require("node:path");

const ACCOUNTS = [
  { id: "a1", name: "Demo A", currency: "USD", balance: 1000, available: 900, pnl: 12.5, active: true },
  { id: "a2", name: "Demo B", currency: "USD", balance: 500, available: 500, pnl: 0, active: false },
];
const POSITION = { id: "p1", symbol: "US100", direction: "BUY", size: 1, open_level: 21000, pnl: -4, currency: "USD" };
const LIVE_ACCOUNTS = [
  { id: "L1", name: "Live", currency: "EUR", balance: 2000, available: 1800, pnl: 0, active: true },
  { id: "L2", name: "Oszczędności", currency: "PLN", balance: 700, available: 700, pnl: 0, active: false },
];
const OTHER_LIVE_POSITIONS = [{ id: "op1", symbol: "DE40", direction: "BUY", size: 1, open_level: 19000, pnl: 2, currency: "PLN" }];
const onL2 = (init?: unknown) => (init as { headers?: Record<string, string> } | undefined)?.headers?.["X-Capital-Account"] === "L2";
const LIVE_POSITIONS = [
  { id: "lp1", symbol: "US100", direction: "BUY", size: 1, open_level: 21000, pnl: 5, currency: "EUR" },
  { id: "lp2", symbol: "GOLD", direction: "SELL", size: 2, open_level: 2300, pnl: -1, currency: "EUR" },
];
const LIVE_ORDERS = [{ id: "lo1", symbol: "EURUSD", direction: "BUY", size: 1, order_type: "LIMIT", level: 1.05 }];

function demoGateway() {
  return fakeHttp({ "/accounts": ACCOUNTS, "/positions": [POSITION], "PUT /accounts/active": ACCOUNTS[1] });
}
function liveGateway(closeAll: unknown = { items: [{ kind: "position", id: "lp1", symbol: "US100", status: "CLOSED" }, { kind: "position", id: "lp2", symbol: "GOLD", status: "REJECTED", reason: "rynek zamknięty" }, { kind: "working_order", id: "lo1", symbol: "EURUSD", status: "CANCELLED" }] }) {
  return fakeHttp({
    "/accounts?all=true": LIVE_ACCOUNTS,
    "/positions": (init?: unknown) => (onL2(init) ? OTHER_LIVE_POSITIONS : LIVE_POSITIONS),
    "/working-orders": (init?: unknown) => (onL2(init) ? [] : LIVE_ORDERS),
    "POST /positions/close-all": closeAll,
  });
}

afterEach(() => {
  (globalThis as { tabFocused?: boolean }).tabFocused = true;
});

describe("AccountScreen — demo", () => {
  it("shows the accounts with their balance and the open positions of the active one", async () => {
    await renderScreen(<AccountScreen />, { gateway: demoGateway() });

    expect(await screen.findByText("Demo A")).toBeTruthy();
    expect(screen.getByText("Demo B")).toBeTruthy();
    expect(await screen.findByText("US100")).toBeTruthy();
  });

  it("switches the active account only after Face ID confirms", async () => {
    const gateway = demoGateway();
    const authenticate = jest.fn(async () => true);
    await renderScreen(<AccountScreen authenticate={authenticate} />, { gateway });
    await screen.findByText("Demo B");

    await fireEvent.press(screen.getByRole("button", { name: "Ustaw jako aktywne" }));

    await waitFor(() => expect(gateway.calls.some((c) => c.method === "PUT" && c.path === "/accounts/active")).toBe(true));
    expect(authenticate).toHaveBeenCalledWith(expect.stringContaining("Demo B"));
  });

  it("sends nothing when Face ID is refused, and says so", async () => {
    const gateway = demoGateway();
    await renderScreen(<AccountScreen authenticate={async () => false} />, { gateway });
    await screen.findByText("Demo B");

    await fireEvent.press(screen.getByRole("button", { name: "Ustaw jako aktywne" }));

    expect(await screen.findByText(/Nie potwierdzono tożsamości/)).toBeTruthy();
    expect(gateway.calls.some((c) => c.method === "PUT")).toBe(false);
  });

  it("makes no request while its tab is not on screen", async () => {
    (globalThis as { tabFocused?: boolean }).tabFocused = false;
    const gateway = demoGateway();
    await renderScreen(<AccountScreen />, { gateway });

    expect(gateway.calls).toEqual([]);
  });
});

describe("AccountScreen — live", () => {
  it("asks with the list of what it will close, marked as real money, before anything is sent", async () => {
    const live = liveGateway();
    await renderScreen(<AccountScreen authenticate={async () => true} />, { gateway: demoGateway(), liveGateway: live });
    await screen.findByText("Live");

    await fireEvent.press(await screen.findByRole("button", { name: "Zamknij wszystko" }));

    expect(await screen.findByText(/PRAWDZIWE PIENIĄDZE · KONTO LIVE/)).toBeTruthy();
    expect(screen.getByText(/2 pozycji, 1 zleceń/)).toBeTruthy();
    expect(live.calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("closes nothing when Face ID is refused", async () => {
    const live = liveGateway();
    await renderScreen(<AccountScreen authenticate={async () => false} />, { gateway: demoGateway(), liveGateway: live });
    await fireEvent.press(await screen.findByRole("button", { name: "Zamknij wszystko" }));

    const buttons = await screen.findAllByRole("button", { name: "Zamknij wszystko" });
    await fireEvent.press(buttons[buttons.length - 1]!);

    expect(await screen.findByText(/Nic nie zamknięto/)).toBeTruthy();
    expect(live.calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("shows what happened to each position and order, naming the one that was not closed, and reads the list again", async () => {
    const live = liveGateway();
    await renderScreen(<AccountScreen authenticate={async () => true} />, { gateway: demoGateway(), liveGateway: live });
    await fireEvent.press(await screen.findByRole("button", { name: "Zamknij wszystko" }));
    const buttons = await screen.findAllByRole("button", { name: "Zamknij wszystko" });
    const readsBefore = live.calls.filter((c) => c.path === "/positions").length;

    await fireEvent.press(buttons[buttons.length - 1]!);

    expect(await screen.findByText(/NIE zamknięta — rynek zamknięty/)).toBeTruthy();
    expect(screen.getByText("zamknięta")).toBeTruthy();
    expect(screen.getByText("anulowane")).toBeTruthy();
    await waitFor(() => expect(live.calls.filter((c) => c.path === "/positions").length).toBeGreaterThan(readsBefore));
  });

  it("shows every live account, and another one's positions read only with no way to close them", async () => {
    await renderScreen(<AccountScreen />, { gateway: demoGateway(), liveGateway: liveGateway() });
    expect(await screen.findByText("system może tu handlować")).toBeTruthy();

    await fireEvent.press(screen.getByRole("button", { name: "Konto Oszczędności" }));

    expect(await screen.findByText("DE40")).toBeTruthy();
    expect(screen.getByText(/system nie może handlować na tym koncie/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Zamknij wszystko" })).toBeNull();
  });

  it("shows no live account where the build does not know its address", async () => {
    await renderScreen(<AccountScreen />, { gateway: demoGateway(), liveGateway: null });
    await screen.findByText("Demo A");

    expect(screen.queryByText(/LIVE · PRAWDZIWE/)).toBeNull();
  });
});

describe("the phone does not trade", () => {
  it("offers no button that places, amends or closes a single order", async () => {
    await renderScreen(<AccountScreen />, { gateway: demoGateway(), liveGateway: liveGateway() });
    await screen.findByText("Live");

    const labels = screen.getAllByRole("button").map((b) => String(b.props.accessibilityLabel ?? ""));

    expect(labels.filter((l) => /kup|sprzedaj|buy|sell|zlec|otwórz|zmień|zamknij pozycj/i.test(l))).toEqual([]);
  });

  it("has exactly two writing calls in the account client: the active-account switch and close-all", () => {
    const source = readFileSync(join(__dirname, "..", "accounts", "api.ts"), "utf8");
    const writes = [...source.matchAll(/method: "(PUT|POST|DELETE|PATCH)"/g)].map((m: RegExpMatchArray) => m[1]);

    expect(writes).toEqual(["PUT", "POST"]);
    expect(source).toContain("/accounts/active");
    expect(source).toContain("/positions/close-all");
    expect(source).not.toMatch(/\/orders|\/working-orders\/\$|DELETE/);
  });
});

describe("polling", () => {
  it("polls every ten seconds while the tab is showing and not at all otherwise", () => {
    expect(POLL_MS).toBe(10_000);
    expect(pollWhile(true)).toBe(10_000);
    expect(pollWhile(false)).toBe(false);
  });
});
