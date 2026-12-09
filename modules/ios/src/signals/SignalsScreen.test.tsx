import { fireEvent, screen, waitFor } from "@testing-library/react-native";
import { CATALOG } from "../../test/alerts.ts";
import { fakeHttp, renderScreen } from "../../test/render.tsx";
import { ApiError } from "../api/http.ts";
import { sparkline, isToday } from "./format.ts";
import { openRule } from "../alerts/ruleTarget.ts";
import { SignalsScreen } from "./SignalsScreen.tsx";
import { requestAlarm } from "../alarm/alarm.ts";

jest.mock("../alarm/alarm.ts", () => ({
  alarmState: jest.fn(() => "undetermined"),
  requestAlarm: jest.fn(async () => "denied"),
  takePendingLink: jest.fn(() => null),
}));

const rule = (over = {}) => ({
  id: 1,
  name: "US100 pod 21000",
  enabled: true,
  disabled_reason: null,
  last_fired_at: null,
  defects: [],
  destination: null,
  bot: null,
  push_enabled: true,
  source: { kind: "condition", tool_name: "get_last_price", arguments: { symbol: "US100" }, field_path: "close", comparison: "lt", threshold: "21000", poll_interval_seconds: 60 },
  template: "",
  cooldown_seconds: 900,
  mode: "repeat",
  max_per_hour: null,
  ...over,
});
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

describe("SignalsScreen — writing a rule on the phone", () => {
  const listed = { "/alerts/rules": [], "/alerts/catalog": CATALOG };

  it("writes a new push-only rule through the contract", async () => {
    let sent: unknown;
    const http = fakeHttp({ ...listed, "POST /alerts/rules": (init?: { body?: unknown }) => ((sent = init?.body), rule({ id: 9 })) });
    await renderScreen(<SignalsScreen />, { workbench: http });

    await fireEvent.press(await screen.findByRole("button", { name: "Nowa reguła" }));
    await fireEvent.changeText(await screen.findByLabelText("Nazwa reguły"), "US100 pod 20000");
    await fireEvent.press(screen.getByRole("button", { name: "US100" }));
    await fireEvent.press(screen.getByRole("button", { name: "poniżej" }));
    await fireEvent.changeText(screen.getByLabelText("Próg"), "20000");
    await fireEvent.press(screen.getByRole("button", { name: "Zapisz" }));

    expect(await screen.findByText("Reguła „US100 pod 20000” zapisana.")).toBeTruthy();
    expect(sent).toMatchObject({ name: "US100 pod 20000", destination: null, push_enabled: true, source: { tool_name: "get_last_price", arguments: { symbol: "US100" }, comparison: "lt", threshold: "20000" } });
  });

  it("asks for alarms when the alarm is first switched on, saves it anyway, and drops it with push", async () => {
    const sent: { alarm?: boolean }[] = [];
    const http = fakeHttp({ ...listed, "POST /alerts/rules": (init?: { body?: { alarm?: boolean } }) => (sent.push(init?.body ?? {}), rule({ id: 9 })) });
    await renderScreen(<SignalsScreen />, { workbench: http });

    await fireEvent.press(await screen.findByRole("button", { name: "Nowa reguła" }));
    await fireEvent.changeText(await screen.findByLabelText("Nazwa reguły"), "budzik");
    await fireEvent.changeText(screen.getByLabelText("Próg"), "20000");
    await fireEvent(screen.getByLabelText("Alarm"), "valueChange", true);

    expect(requestAlarm).toHaveBeenCalledTimes(1);
    expect(await screen.findByText("Alarmy są wyłączone w Ustawieniach — przyjdzie tylko głośny push.")).toBeTruthy();
    await fireEvent(screen.getByLabelText("Push"), "valueChange", false);
    expect(screen.queryByLabelText("Alarm")).toBeNull();
    await fireEvent(screen.getByLabelText("Push"), "valueChange", true);
    expect(screen.getByLabelText("Alarm").props.value).toBe(false);
    await fireEvent(screen.getByLabelText("Alarm"), "valueChange", true);
    await fireEvent.press(screen.getByRole("button", { name: "Zapisz" }));

    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0].alarm).toBe(true);
  });

  it("keeps the sheet open with the package's reason beside its field when the rule is refused", async () => {
    const refusal = new ApiError(422, "the rule cannot work as written", [{ field: "source.poll_interval_seconds", message: "a rule may look no more often than every 30 s; got 5" }]);
    const http = fakeHttp({ ...listed, "POST /alerts/rules": refusal });
    await renderScreen(<SignalsScreen />, { workbench: http });

    await fireEvent.press(await screen.findByRole("button", { name: "Nowa reguła" }));
    await fireEvent.changeText(await screen.findByLabelText("Nazwa reguły"), "za często");
    await fireEvent.changeText(screen.getByLabelText("Próg"), "1");
    await fireEvent.changeText(screen.getByLabelText("Interwał w sekundach"), "5");
    await fireEvent.press(screen.getByRole("button", { name: "Zapisz" }));

    expect(await screen.findByText("a rule may look no more often than every 30 s; got 5")).toBeTruthy();
    expect(screen.getByLabelText("Nazwa reguły").props.value).toBe("za często");
  });

  it("opens the sheet of the rule a push about the agent's write names, with its badge and its formula read only", async () => {
    const formula = rule({
      id: 3,
      name: "US100 przy EMA 12",
      source: { kind: "condition", tool_name: "formula_value", arguments: { symbol: "US100", resolution: "HOUR", formula: "abs(close - ema(12))" }, field_path: "value", comparison: "lte", threshold: "20", poll_interval_seconds: 60 },
      created_by: "agent",
      created_at: "2026-12-07T10:00:00Z",
      updated_by: "agent",
      updated_at: "2026-12-07T10:00:00Z",
    });
    const catalog = {
      ...CATALOG,
      tools: [...CATALOG.tools, { name: "formula_value", description: "A formula now.", source: "strategies", arguments: { properties: { symbol: { type: "string" }, resolution: { type: "string" }, formula: { type: "string" } } }, number_fields: ["value"] }],
    };
    const http = fakeHttp({ "/alerts/rules": [rule(), formula], "/alerts/rules/3/history": { checks: [], fires: [] }, "/alerts/catalog": catalog });

    openRule(3);
    await renderScreen(<SignalsScreen />, { workbench: http });

    expect((await screen.findByLabelText("Formuła")).props.children).toBe("abs(close - ema(12))");
    expect(screen.queryByLabelText("formula")).toBeNull();
    expect(screen.getAllByText("od agenta")).toHaveLength(2);
    expect(screen.getAllByText(/^Założył agent/)).toHaveLength(1);
  });

  it("removes a rule only after it is confirmed", async () => {
    const http = fakeHttp({
      "/alerts/rules": [rule()],
      "/alerts/rules/1/history": { checks: [], fires: [] },
      "/alerts/catalog": CATALOG,
      "DELETE /alerts/rules/1": () => undefined,
    });
    await renderScreen(<SignalsScreen />, { workbench: http });

    await fireEvent.press(await screen.findByRole("button", { name: "US100 pod 21000" }));
    await fireEvent.press(await screen.findByRole("button", { name: "Usuń regułę" }));
    expect(http.calls.some((c) => c.method === "DELETE")).toBe(false);
    await fireEvent.press(screen.getByRole("button", { name: "Usuń na pewno" }));

    expect(await screen.findByText("Reguła „US100 pod 21000” usunięta.")).toBeTruthy();
    expect(http.calls.some((c) => c.method === "DELETE" && c.path === "/alerts/rules/1")).toBe(true);
  });

  it("removes a rule straight from the list, without opening it, only after it is confirmed", async () => {
    const http = fakeHttp({ "/alerts/rules": [rule()], "/alerts/rules/1/history": { checks: [], fires: [] }, "DELETE /alerts/rules/1": () => undefined });
    await renderScreen(<SignalsScreen />, { workbench: http });

    await fireEvent.press(await screen.findByRole("button", { name: "Usuń regułę US100 pod 21000" }));
    expect(http.calls.some((c) => c.method === "DELETE")).toBe(false);
    await fireEvent.press(screen.getByRole("button", { name: "Usuń na pewno" }));

    expect(await screen.findByText("Reguła „US100 pod 21000” usunięta.")).toBeTruthy();
    expect(http.calls.some((c) => c.method === "DELETE" && c.path === "/alerts/rules/1")).toBe(true);
    expect(http.calls.some((c) => c.path === "/alerts/catalog")).toBe(false);
  });
});
