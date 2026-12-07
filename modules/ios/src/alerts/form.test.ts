import { CATALOG } from "../../test/alerts.ts";
import { argumentFields, blankForm, channelsOf, formFrom, formProblem, inputFrom, previewOf, pushNote, type RuleIn } from "./form.ts";

const PRICE: RuleIn = {
  name: "US100 pod 20000",
  source: { kind: "condition", tool_name: "get_last_price", arguments: { symbol: "US100" }, field_path: "close", comparison: "lt", threshold: "20000", poll_interval_seconds: 60 },
  destination: null,
  bot: null,
  push_enabled: true,
  template: "",
  cooldown_seconds: null,
  mode: "once",
  max_per_hour: null,
  enabled: true,
};

describe("the rule form on the phone", () => {
  it("starts a new rule on push alone, on the first tool that has a number to watch", () => {
    const blank = blankForm(CATALOG);

    expect(blank).toMatchObject({ push: true, destination: "", tool: "get_last_price", fieldPath: "close", interval: "60" });
  });

  it("gives back the rule it was filled with, a push-only one as well as one through a chosen bot", () => {
    expect(inputFrom(formFrom(PRICE, CATALOG), CATALOG)).toEqual(PRICE);
    const both = { ...PRICE, destination: "desk", bot: "a_bot" };
    expect(inputFrom(formFrom(both, CATALOG), CATALOG)).toEqual(both);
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
