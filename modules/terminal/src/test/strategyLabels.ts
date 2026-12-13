import type { StrategyItem } from "../strategies/strategiesApi";

/** A strategy as it is before anyone labelled it: what a test about something else spreads into its item. */
export const UNLABELLED: Pick<
  StrategyItem,
  "group" | "status" | "tags" | "origin" | "originAutomation" | "originRunId" | "latestRun"
> = {
  group: null,
  status: "new",
  tags: [],
  origin: "agent",
  originAutomation: null,
  originRunId: null,
  latestRun: null,
};
