import { describe, expect, it } from "vitest";
import {
  activeFilters,
  filterRuns,
  filterStrategies,
  groupsOf,
  NO_RUN_FILTER,
  NO_STRATEGY_FILTER,
  nextSort,
  sectionStrategies,
  shortName,
  sortRuns,
  timeframesOf,
  trials,
} from "./order";
import type { RunItem, StrategyItem } from "./strategiesApi";
import { UNLABELLED } from "../test/strategyLabels";

const strategy = (
  id: number,
  name: string,
  timeframe: string,
  changed: string,
  labels: Partial<StrategyItem> = {},
): StrategyItem => ({
  id,
  name,
  symbol: "US100",
  timeframe,
  latestRevision: 1,
  latestAuthor: "agent",
  changedAt: new Date(changed),
  createdAt: new Date(changed),
  archivedAt: null,
  trials: 0,
  conversationId: null,
  ...UNLABELLED,
  ...labels,
});

const withResult = (annual: number) => ({
  latestRun: { runId: 1, trades: 3, returnPct: annual, annualReturnPct: annual, sharpe: 1, finishedAt: null },
});
const NEWEST_FIRST = { key: "created", descending: true } as const;

const run = (id: number, sharpe: number | null): RunItem => ({
  id,
  strategyId: 1,
  revision: 1,
  status: "done",
  reason: null,
  requestedBy: "agent",
  from: new Date("2026-01-01T00:00:00Z"),
  to: new Date("2026-02-01T00:00:00Z"),
  queuedAt: new Date("2026-02-01T00:00:00Z"),
  headline:
    sharpe === null
      ? null
      : {
          trades: 1,
          totalR: null,
          expectancyR: null,
          maxDrawdownR: null,
          sharpe,
          returnPct: null,
          annualReturnPct: null,
          costsSource: "broker",
          withoutCosts: false,
        },
});

describe("sectionStrategies", () => {
  const items = [
    strategy(1, "a", "HOUR", "2026-10-01T00:00:00Z", { group: "FOMC", tags: ["momentum", "kalendarz"] }),
    strategy(2, "b", "HOUR", "2026-10-03T00:00:00Z", { group: "fomc" }),
    strategy(3, "c", "MINUTE_5", "2026-10-02T00:00:00Z", { group: "Laboratorium", tags: ["momentum"] }),
    strategy(4, "d", "HOUR", "2026-10-04T00:00:00Z"),
  ];

  it("puts a strategy without a group in a section of its own, last, and a group is one whatever its case", () => {
    const sections = sectionStrategies(items, "group", NEWEST_FIRST, "name");

    expect(sections.map((s) => [s.label, s.strategies.map((x) => x.item.id)])).toEqual([
      ["FOMC", [2, 1]],
      ["Laboratorium", [3]],
      ["bez grupy", [4]],
    ]);
  });

  it("stands a strategy with two tags in both their sections", () => {
    const sections = sectionStrategies(items, "tag", NEWEST_FIRST, "count");

    expect(sections.map((s) => [s.label, s.strategies.map((x) => x.item.id)])).toEqual([
      ["momentum", [3, 1]],
      ["kalendarz", [1]],
      ["bez tagów", [4, 2]],
    ]);
  });

  it("orders sections by their newest change, and statuses and intervals in their own order", () => {
    expect(sectionStrategies(items, "group", NEWEST_FIRST, "recent").map((s) => s.label)).toEqual(["FOMC", "Laboratorium", "bez grupy"]);
    const staged = [strategy(1, "a", "HOUR", "2026-10-01T00:00:00Z", { status: "rejected" }), strategy(2, "b", "HOUR", "2026-10-01T00:00:00Z", { status: "watch" })];
    expect(sectionStrategies(staged, "status", NEWEST_FIRST, "name").map((s) => s.label)).toEqual(["obserwacja", "odrzucona"]);
    expect(sectionStrategies(items, "timeframe", NEWEST_FIRST, "name").map((s) => s.key)).toEqual(["MINUTE_5", "HOUR"]);
  });

  it("keeps a strategy without a result last whichever way the result is turned", () => {
    const results = [
      strategy(1, "a", "HOUR", "2026-10-01T00:00:00Z", withResult(0.04)),
      strategy(2, "b", "HOUR", "2026-10-01T00:00:00Z"),
      strategy(3, "c", "HOUR", "2026-10-01T00:00:00Z", withResult(0.12)),
    ];
    const ids = (descending: boolean) =>
      sectionStrategies(results, "none", { key: "result", descending }, "name")[0].strategies.map((x) => x.item.id);

    expect(ids(true)).toEqual([3, 1, 2]);
    expect(ids(false)).toEqual([1, 3, 2]);
  });

  it("strips the instrument and interval the card already shows, and keeps a name that is nothing else", () => {
    expect(shortName(strategy(1, "US100 M5 — ORB 15 min", "MINUTE_5", "2026-10-01T00:00:00Z"))).toBe("ORB 15 min");
    expect(shortName(strategy(1, "US100 pullback", "HOUR_4", "2026-10-01T00:00:00Z"))).toBe("US100 pullback");
  });
});

describe("filterStrategies", () => {
  const items = [
    strategy(1, "US100 H1 — cofnięcie", "HOUR", "2026-10-01T00:00:00Z", { status: "rejected", group: "FOMC" }),
    strategy(2, "US100 M5 — ORB", "MINUTE_5", "2026-10-01T00:00:00Z", { status: "candidate", group: "FOMC", tags: ["wybicie"] }),
    strategy(3, "US100 M5 — luka", "MINUTE_5", "2026-10-01T00:00:00Z", { status: "candidate", origin: "operator" }),
  ];
  const ids = (filter: Partial<typeof NO_STRATEGY_FILTER>) =>
    filterStrategies(items, { ...NO_STRATEGY_FILTER, ...filter }).shown.map((s) => s.id);

  it("hides rejected strategies by default and counts them, unless shown or asked for", () => {
    expect(filterStrategies(items, NO_STRATEGY_FILTER).hiddenRejected).toBe(1);
    expect(ids({})).toEqual([2, 3]);
    expect(ids({ showRejected: true })).toEqual([1, 2, 3]);
    expect(ids({ status: "rejected" })).toEqual([1]);
  });

  it("narrows jointly by every filter given", () => {
    expect(ids({ group: "fomc", timeframe: "MINUTE_5" })).toEqual([2]);
    expect(ids({ tag: "wybicie", origin: "operator" })).toEqual([]);
    expect(ids({ query: "luka", status: "candidate" })).toEqual([3]);
  });

  it("names the filters in force for an empty result", () => {
    expect(activeFilters({ ...NO_STRATEGY_FILTER, tag: "wybicie", symbol: "GOLD" })).toEqual(["tag „wybicie”", "instrument GOLD"]);
  });

  it("offers the groups in use once each, and the intervals from the shortest", () => {
    expect(groupsOf([...items, strategy(4, "x", "HOUR", "2026-10-01T00:00:00Z", { group: "fomc" })])).toEqual(["FOMC"]);
    expect(timeframesOf(items)).toEqual(["MINUTE_5", "HOUR"]);
  });
});

describe("trials", () => {
  it.each([
    [1, "1 próba"],
    [3, "3 próby"],
    [5, "5 prób"],
    [12, "12 prób"],
    [22, "22 próby"],
  ])("counts %i the Polish way", (count, said) => {
    expect(trials(count)).toBe(said);
  });
});

describe("sortRuns", () => {
  it("turns a column both ways and keeps runs without a number last", () => {
    const runs = [run(1, 0.5), run(2, null), run(3, 1.2)];
    const descending = nextSort(null, "sharpe");

    expect(sortRuns(runs, descending).map((r) => r.id)).toEqual([3, 1, 2]);
    expect(sortRuns(runs, nextSort(descending, "sharpe")).map((r) => r.id)).toEqual([1, 3, 2]);
  });
});

describe("filterRuns", () => {
  const strategies = [
    strategy(1, "US100 H1 — cofnięcie do EMA", "HOUR", "2026-10-01T00:00:00Z"),
    strategy(2, "US100 M5 — ORB 15 min", "MINUTE_5", "2026-10-01T00:00:00Z", { group: "FOMC", status: "candidate", tags: ["wybicie"] }),
  ];
  const of = (id: number, strategyId: number, sharpe: number | null, annual: number | null, from: string, to: string): RunItem => {
    const base = run(id, sharpe);
    return {
      ...base,
      strategyId,
      from: new Date(from),
      to: new Date(to),
      headline: base.headline && { ...base.headline, annualReturnPct: annual },
    };
  };
  const runs = [
    of(1, 1, 1.5, 0.3, "2025-01-01T00:00:00Z", "2025-12-31T00:00:00Z"),
    of(2, 2, 0.4, -0.1, "2024-01-01T00:00:00Z", "2026-06-30T00:00:00Z"),
    of(3, 2, null, null, "2025-03-01T00:00:00Z", "2025-04-01T00:00:00Z"),
  ];
  const ids = (filter: Partial<typeof NO_RUN_FILTER>) => filterRuns(runs, { ...NO_RUN_FILTER, ...filter }, strategies).map((r) => r.id);

  it("narrows by the strategy's name, interval and labels", () => {
    expect(ids({})).toEqual([1, 2, 3]);
    expect(ids({ name: "orb" })).toEqual([2, 3]);
    expect(ids({ timeframe: "HOUR" })).toEqual([1]);
    expect(ids({ group: "fomc" })).toEqual([2, 3]);
    expect(ids({ status: "candidate", tag: "wybicie" })).toEqual([2, 3]);
    expect(ids({ tag: "momentum" })).toEqual([]);
  });

  it("keeps a run whose tested range lies within the days given", () => {
    expect(ids({ from: "2025-01-01" })).toEqual([1, 3]);
    expect(ids({ from: "2025-01-01", to: "2025-06-30" })).toEqual([3]);
  });

  it("takes minimums in percent and Polish decimals, and drops a run with no number in that column", () => {
    expect(ids({ minSharpe: "0,5" })).toEqual([1]);
    expect(ids({ minAnnualReturnPct: "-20" })).toEqual([1, 2]);
    expect(ids({ minAnnualReturnPct: "10" })).toEqual([1]);
    expect(ids({ minSharpe: "abc" })).toEqual([1, 2, 3]);
  });
});
