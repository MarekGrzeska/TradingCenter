/**
 * Skills' and runs' artifacts, under `/automations` of the workbench — which may not have the package at all: then the
 * list answers 404 and the tab says so rather than showing nothing. A body arrives as data and is shown only in a frame.
 */

import { noIdentity, type Identity } from "../auth/identity";
import type { components } from "../data/contract.automations.generated";
import { jsonClient, statusMapper } from "../data/http";
import { MarketDataError } from "../data/types";

type Schemas = components["schemas"];

export interface ArtifactItem {
  id: number;
  title: string;
  kind: "html" | "markdown";
  collection: string;
  summary: string;
  sourceUrl: string | null;
  symbol: string | null;
  author: "run" | "agent" | "operator";
  automation: string | null;
  /** The run that saved it, whose questions are shown beside it. */
  runId: number | null;
  sizeBytes: number;
  createdAt: Date;
}

export interface ArtifactPage {
  /** False when the workbench has no automations package — not the same as a package with nothing in it. */
  present: boolean;
  items: ArtifactItem[];
  nextBefore: number | null;
}

export interface Collection {
  collection: string;
  artifacts: number;
}

export interface ArtifactQuery {
  /** Words in the title or the summary, never the body; searched by the package. */
  q?: string;
  collection: string | null;
  automation?: string | null;
  before: number | null;
}

export interface ArtifactsApi {
  list(query: ArtifactQuery, signal: AbortSignal): Promise<ArtifactPage>;
  collections(signal: AbortSignal): Promise<Collection[]>;
  /** The names of the automations, for the filter; empty when the package is not there. */
  automations(signal: AbortSignal): Promise<string[]>;
  read(id: number, signal: AbortSignal): Promise<{ item: ArtifactItem; body: string }>;
  remove(id: number, signal: AbortSignal): Promise<void>;
}

const mapStatus = statusMapper({ 403: "refused", 404: "not-found", 422: "refused" });

export function toItem(wire: Schemas["ArtifactOut"]): ArtifactItem {
  return {
    id: wire.id,
    title: wire.title,
    kind: wire.kind,
    collection: wire.collection,
    summary: wire.summary,
    sourceUrl: wire.source_url,
    symbol: wire.symbol,
    author: wire.author,
    automation: wire.automation,
    runId: wire.run_id,
    sizeBytes: wire.size_bytes,
    createdAt: new Date(wire.created_at),
  };
}

export function createArtifactsApi(httpBase: string, identity: Identity = noIdentity): ArtifactsApi {
  const http = jsonClient("the automations package", mapStatus, identity);
  return {
    async list({ q, collection, automation, before }, signal) {
      const params = new URLSearchParams({ limit: "50" });
      if (q?.trim()) params.set("q", q.trim());
      if (collection) params.set("collection", collection);
      if (automation) params.set("automation", automation);
      if (before !== null) params.set("before", String(before));
      try {
        const page = await http.json<Schemas["ArtifactsOut"]>(`${httpBase}/artifacts?${params}`, { signal });
        return { present: true, items: page.artifacts.map(toItem), nextBefore: page.next_before };
      } catch (cause) {
        if (cause instanceof MarketDataError && cause.kind === "not-found") {
          return { present: false, items: [], nextBefore: null };
        }
        throw cause;
      }
    },
    async collections(signal) {
      try {
        const answer = await http.json<Schemas["CollectionsOut"]>(`${httpBase}/artifact-collections`, { signal });
        return answer.collections.map((c) => ({ collection: c.collection, artifacts: c.artifacts }));
      } catch (cause) {
        if (cause instanceof MarketDataError && cause.kind === "not-found") return [];
        throw cause;
      }
    },
    async automations(signal) {
      try {
        const answer = await http.json<Schemas["AutomationsOut"]>(`${httpBase}/automations`, { signal });
        return answer.automations.map((a) => a.name);
      } catch (cause) {
        if (cause instanceof MarketDataError && cause.kind === "not-found") return [];
        throw cause;
      }
    },
    async read(id, signal) {
      const answer = await http.json<Schemas["ArtifactBodyOut"]>(`${httpBase}/artifacts/${id}`, { signal });
      return { item: toItem(answer.artifact), body: answer.body };
    },
    async remove(id, signal) {
      await http.send(`${httpBase}/artifacts/${id}`, { method: "DELETE", signal });
    },
  };
}
