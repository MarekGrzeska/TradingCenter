import { fireEvent, screen, waitFor } from "@testing-library/react-native";
import { fakeHttp, renderScreen } from "../../test/render.tsx";
import { sparkline, isToday } from "./format.ts";
import { SignalsScreen } from "./SignalsScreen.tsx";

const rule = (over = {}) => ({ id: 1, name: "US100 pod 21000", enabled: true, disabled_reason: null, last_fired_at: null, ...over });
const fire = (at: string, text: string) => ({ at, text, state: "delivered", reason: null, push_state: "delivered", push_reason: null });

describe("SignalsScreen — alerts", () => {
  it("lists today's fires, not yesterday's, with the rule behind each", async () => {
    const http = fakeHttp({
      "/alerts/rules": [rule()],
      "/alerts/rules/1/history": { checks: [], fires: [fire("2026-12-04T09:00:00Z", "US100 spadł poniżej 21000"), fire("2026-12-03T09:00:00Z", "wczorajszy")] },
    });
    await renderScreen(<SignalsScreen />, { workbench: http });

    expect(await screen.findByText("US100 spadł poniżej 21000")).toBeTruthy();
    expect(screen.queryByText("wczorajszy")).toBeNull();
  });

  it("switches a rule off through the contract", async () => {
    const http = fakeHttp({ "/alerts/rules": [rule()], "/alerts/rules/1/history": { checks: [], fires: [] }, "PATCH /alerts/rules/1": rule({ enabled: false }) });
    await renderScreen(<SignalsScreen />, { workbench: http });

    await fireEvent(await screen.findByLabelText("Reguła US100 pod 21000"), "valueChange", false);

    await waitFor(() => expect(http.calls.some((c) => c.method === "PATCH" && c.path === "/alerts/rules/1")).toBe(true));
  });
});

describe("SignalsScreen — strategies and teams", () => {
  it("shows a strategy's report from its latest finished run, read only", async () => {
    const http = fakeHttp({
      "/strategies/strategies": [{ id: 3, name: "Poranek EU", symbol: "US100", timeframe: "H1", latest_revision: 2 }],
      "/strategies/runs?strategy_id=3&limit=5": [{ id: 11, status: "done" }],
      "/strategies/runs/11": { id: 11, report: { equity: [[1, 100], [2, 110], [3, 105]], return_pct: 5, annual_return_pct: 12, max_drawdown_pct: 3, sharpe: 1.4, trades: 40, win_rate: 0.55, profit_factor: 1.6 } },
      "/strategies/runs/11/trades?limit=1": { run_id: 11, total: 40, trades: [] },
      "/strategies/runs/11/trades?offset=35&limit=5": { run_id: 11, total: 40, trades: [{ seq: 40, side: "long", entry_price: 100, exit_price: 101, exit_time: "2026-12-03T10:00:00Z", exit_reason: "target", result_money: 12.5 }] },
    });
    await renderScreen(<SignalsScreen />, { workbench: http });
    await fireEvent.press(await screen.findByRole("tab", { name: "Strategie" }));
    await fireEvent.press(await screen.findByRole("button", { name: "Poranek EU" }));

    expect(await screen.findByText("1.40")).toBeTruthy();
    expect(await screen.findByText(/Long 100 → 101/)).toBeTruthy();
    expect(http.calls.every((c) => c.method === "GET")).toBe(true);
  });

  it("starts a team's run by hand", async () => {
    const http = fakeHttp({
      "/teams": [{ id: 5, name: "Poranny przegląd", description: "co rano", archived_at: null }],
      "/teams/5/runs": [{ id: 70, status: "completed", created_at: "2026-12-04T07:00:00Z", stopped_reason: null }],
      "POST /teams/5/runs": { id: 71, status: "running", created_at: "2026-12-04T10:00:00Z", stopped_reason: null },
    });
    await renderScreen(<SignalsScreen />, { workbench: http });
    await fireEvent.press(await screen.findByRole("tab", { name: "Zespoły" }));

    await fireEvent.press(await screen.findByRole("button", { name: "Uruchom" }));

    await waitFor(() => expect(http.calls.some((c) => c.method === "POST" && c.path === "/teams/5/runs")).toBe(true));
  });
});

describe("signals helpers", () => {
  it("knows a local day, and reduces an equity curve to heights between 0 and 1 skipping gaps", () => {
    expect(isToday("2026-12-04T09:00:00", new Date("2026-12-04T23:00:00"))).toBe(true);
    expect(isToday("2026-12-03T09:00:00", new Date("2026-12-04T09:00:00"))).toBe(false);
    expect(sparkline([[1, 100], [2, null], [3, 200]], 10)).toEqual([0, 1]);
    expect(sparkline([], 10)).toEqual([]);
  });
});
