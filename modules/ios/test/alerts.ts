// The catalogue of the alerts package as the rule form tests read it: one watchable tool, one that is not, one event type,
// a recipient with one bot and one with two.
import type { Catalog } from "../src/alerts/form.ts";

export const CATALOG: Catalog = {
  tools: [
    {
      name: "get_last_price",
      description: "The latest candle of a pair.",
      source: "market",
      arguments: { properties: { symbol: { type: "string" }, resolution: { anyOf: [{ type: "string" }, { type: "null" }] } }, required: ["symbol"] },
      number_fields: ["close"],
    },
    { name: "list_pairs", description: "Pairs.", source: "market", arguments: {}, number_fields: [] },
  ],
  event_types: [
    {
      name: "youtube.film.read",
      description: "A film was read.",
      schema: { properties: { channel: { type: "string" }, score: { type: "integer" }, short: { type: "boolean" } } },
      announced_by: "youtube",
      last_announced_at: "2026-12-01T00:00:00Z",
      seen: { channel: ["Gold Talk"] },
    },
  ],
  destinations: [
    { name: "phone", bot: "alerts_bot", receives: true },
    { name: "desk", bot: "a_bot", receives: true },
    { name: "desk", bot: "b_bot", receives: false },
  ],
  gateway: true,
  min_interval_seconds: 30,
  symbols: ["US100", "EURUSD"],
  drafting: true,
  pushing: true,
  devices: 1,
  automating: false,
  automations: [],
};
