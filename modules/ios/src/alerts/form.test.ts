import { CATALOG } from "../../test/alerts.ts";
import {
  argumentFields,
  authorBadge,
  blankForm,
  channelsOf,
  describeSource,
  DRAWING_TOOL,
  FORMULA_TOOL,
  formFrom,
  formProblem,
  inputFrom,
  lastValueOf,
  offeredTools,
  previewOf,
  pushNote,
  alarmNote,
  type Catalog,
  type RuleIn,
} from "./form.ts";

const PRICE: RuleIn = {
  name: "US100 pod 20000",
  source: { kind: "condition", tool_name: "get_last_price", arguments: { symbol: "US100" }, field_path: "close", comparison: "lt", threshold: "20000", poll_interval_seconds: 60 },
  destination: null,
  bot: null,
  push_enabled: true,
  alarm: false,
  template: "",
  cooldown_seconds: null,
  mode: "once",
  max_per_hour: null,
  enabled: true,
  automation: null,
  automation_input: {},
};

describe("the rule form on the phone", () => {
  it("starts a new rule on push alone, on the first tool that has a number to watch", () => {
    const blank = blankForm(CATALOG);

    expect(blank).toMatchObject({ push: true, destination: "", tool: "get_last_price", fieldPath: "close", interval: "60" });
  });

  it("gives back the rule it was filled with — push-only, through a chosen bot, or starting an automation set in the terminal", () => {
    expect(inputFrom(formFrom(PRICE, CATALOG), CATALOG)).toEqual(PRICE);
    const both = { ...PRICE, destination: "desk", bot: "a_bot" };
    expect(inputFrom(formFrom(both, CATALOG), CATALOG)).toEqual(both);
    const starting = { ...PRICE, push_enabled: false, automation: "psv-us100", automation_input: { url: "{url}" } };
    expect(inputFrom(formFrom(starting, CATALOG), CATALOG)).toEqual(starting);
    expect(formProblem(formFrom({ ...starting, name: "x" }, CATALOG), CATALOG)).toBeNull();
  });

  it("sends an alarm only with push, and says where the phone can give only a loud push", () => {
    const ringing = { ...PRICE, alarm: true };
    expect(inputFrom(formFrom(ringing, CATALOG), CATALOG).alarm).toBe(true);
    expect(inputFrom({ ...formFrom(ringing, CATALOG), push: false }, CATALOG).alarm).toBe(false);
    expect(alarmNote("authorized", "once")).toBeNull();
    expect(alarmNote("denied", "once")).toContain("Ustawieniach");
    expect(alarmNote("unsupported", "once")).toContain("iOS 26");
    expect(alarmNote("authorized", "repeat")).toContain("jednorazową");
  });

  it("turns an event filter into the attribute's own types", () => {
    const form = { ...blankForm(CATALOG), name: "film", kind: "event" as const, eventType: "youtube.film.read", terms: [
      { attribute: "score", op: "gte" as const, value: "8" },
      { attribute: "short", op: "eq" as const, value: "false" },
      { attribute: "channel", op: "in" as const, value: "Gold Talk, Macro" },
    ] };

    expect(inputFrom(form, CATALOG).source).toEqual({ kind: "event", event_type: "youtube.film.read", filter: [
      { attribute: "score", op: "gte", value: 8 },
      { attribute: "short", op: "eq", value: false },
      { attribute: "channel", op: "in", value: ["Gold Talk", "Macro"] },
    ] });
  });

  it("refuses a rule that tells nobody, and a recipient with several bots until one is chosen", () => {
    const ready = { ...blankForm(CATALOG), name: "x", threshold: "1" };

    expect(formProblem(ready, CATALOG)).toBeNull();
    expect(formProblem({ ...ready, push: false }, CATALOG)).toMatch(/nikogo/);
    expect(formProblem({ ...ready, destination: "desk", bot: "" }, CATALOG)).toMatch(/bota/);
  });

  it("offers the instruments the archive follows for `symbol`, and says where a push would not reach", () => {
    expect(argumentFields(CATALOG.tools[0], CATALOG.symbols)[0]).toMatchObject({ name: "symbol", kind: "symbol", choices: ["US100", "EURUSD"] });
    expect(pushNote(CATALOG)).toBeNull();
    expect(pushNote({ ...CATALOG, devices: 0 })).toMatch(/telefon/);
    expect(pushNote({ ...CATALOG, pushing: false })).toMatch(/APNs/);
  });

  it("previews the message and names a rule's channels", () => {
    expect(previewOf({ ...formFrom(PRICE, CATALOG), template: "{symbol} {comparison} {threshold}" }, CATALOG)).toBe("US100 poniżej 20000");
    expect(channelsOf({ destination: null, bot: null, push_enabled: true })).toBe("push");
    expect(channelsOf({ destination: "desk", bot: "a_bot", push_enabled: true })).toBe("push + Telegram: desk (@a_bot)");
  });
});

describe("a rule the agent wrote, and a price against an indicator", () => {
  const source = { kind: "condition" as const, tool_name: FORMULA_TOOL, arguments: { symbol: "US100", resolution: "HOUR", formula: "abs(close - ema(12))" }, field_path: "value", comparison: "lte" as const, threshold: "20", poll_interval_seconds: 60 };
  const withFormula: Catalog = {
    ...CATALOG,
    tools: [{ name: FORMULA_TOOL, description: "A formula now.", source: "strategies", arguments: {}, number_fields: ["value"] }, ...CATALOG.tools],
  };

  it("says a formula rule as its instrument, resolution and formula, verbatim", () => {
    expect(describeSource(source)).toBe("US100 · HOUR · abs(close - ema(12)) ≤ 20");
  });

  it("marks only a rule the agent made or wrote last, and says which write was its", () => {
    const when = (iso: string) => iso.slice(11, 16);
    const operator = { created_by: "operator" as const, created_at: "2026-12-07T10:00:00Z", updated_by: "operator" as const, updated_at: "2026-12-07T10:00:00Z" };

    expect(authorBadge(operator, when)).toBeNull();
    expect(authorBadge({ ...operator, updated_by: "agent", updated_at: "2026-12-07T11:00:00Z" }, when)).toEqual({
      label: "od agenta",
      detail: "Założył operator 10:00 · ostatnio zmienił agent 11:00",
    });
  });

  it("says a last value older than ten intervals is not current", () => {
    const now = new Date("2026-12-07T12:00:00Z");

    expect(lastValueOf({ source, last_value: 12.5, last_value_at: "2026-12-07T11:59:30Z" }, now)).toEqual({ text: "ostatnia wartość 12,5 · 30 s temu", stale: false });
    expect(lastValueOf({ source, last_value: 12.5, last_value_at: "2026-12-07T11:00:00Z" }, now)?.stale).toBe(true);
  });

  it("never starts a new rule on the formula, whose text the phone does not type", () => {
    expect(blankForm(withFormula).tool).toBe("get_last_price");
    expect(offeredTools(withFormula, { tool: "" }).map((one) => one.name)).toEqual(["get_last_price"]);
    expect(offeredTools(withFormula, { tool: FORMULA_TOOL }).map((one) => one.name)).toContain(FORMULA_TOOL);
  });
});

describe("a price against a drawing on the chart", () => {
  const source = { kind: "condition" as const, tool_name: DRAWING_TOOL, arguments: { symbol: "US100", drawing_id: 12 }, field_path: "abs_distance", comparison: "lte" as const, threshold: "20", poll_interval_seconds: 60 };
  const withDrawings: Catalog = {
    ...CATALOG,
    tools: [{ name: DRAWING_TOOL, description: "A drawing.", source: "chart", arguments: {}, number_fields: ["abs_distance"] }, ...CATALOG.tools],
  };

  it("says the instrument, the drawing and what is measured", () => {
    expect(describeSource(source)).toBe("US100 · rysunek 12 · abs_distance ≤ 20");
  });

  it("never offers a drawing to a new rule", () => {
    expect(blankForm(withDrawings).tool).toBe("get_last_price");
    expect(offeredTools(withDrawings, { tool: DRAWING_TOOL }).map((one) => one.name)).toContain(DRAWING_TOOL);
    expect(offeredTools(withDrawings, { tool: "" }).map((one) => one.name)).not.toContain(DRAWING_TOOL);
  });
});
