// The archive's indicators as the phone draws them: the catalogue is data (a new indicator needs no app release), the
// computation is one POST per window, and what the operator chose is remembered per instrument on the device.
import type { Http } from "../api/http.ts";
import type { components } from "../data/contract.generated.ts";
import type { IndicatorLayer } from "../chart/bridge.ts";
import type { KeyValue } from "../storage.ts";

type Wire = components["schemas"];
export type CatalogueEntry = Wire["IndicatorCatalogueEntryOut"];
export type IndicatorsOut = Wire["IndicatorsOut"];

/** One indicator as chosen: never the resolved defaults, so a catalogue update cannot silently change what a saved choice draws. */
export interface Selection {
  key: string;
  id: string;
  params: Record<string, number>;
  color: string | null;
}

const epoch = (iso: string): number => Math.floor(Date.parse(iso) / 1000);

export interface IndicatorApi {
  catalogue(signal: AbortSignal): Promise<CatalogueEntry[]>;
  compute(symbol: string, resolution: string, from: number, to: number, selections: Selection[], signal: AbortSignal): Promise<IndicatorsOut>;
}

export function createIndicatorApi(http: Http): IndicatorApi {
  return {
    async catalogue(signal) {
      return (await http.json<Wire["IndicatorsCatalogueOut"]>("/market/indicators", { signal })).indicators;
    },
    async compute(symbol, resolution, from, to, selections, signal) {
      const body: Wire["IndicatorsRequest"] = {
        resolution: resolution as Wire["Resolution"],
        from: new Date(from * 1000).toISOString(),
        // The archive's `to` is exclusive: one second past the last bar keeps it in.
        to: new Date((to + 1) * 1000).toISOString(),
        specs: selections.map((s) => ({ id: s.id, params: s.params })),
        // Closed candles only: a value that moves with every quote is for an alert rule, not for a drawn line.
        include_forming: false,
      };
      return http.json<IndicatorsOut>(`/market/indicators/${encodeURIComponent(symbol)}`, { method: "POST", body, signal });
    },
  };
}

/** The answer joined to the catalogue's rendering rules, in the order asked, as the page wants it. An indicator the archive
 *  could not compute (`error`) or the catalogue no longer knows is left out rather than drawn empty. */
export function buildLayers(selections: Selection[], catalogue: CatalogueEntry[], answer: IndicatorsOut): { times: number[]; layers: IndicatorLayer[]; failed: string[] } {
  const layers: IndicatorLayer[] = [];
  const failed: string[] = [];
  selections.forEach((selection, index) => {
    const entry = catalogue.find((e) => e.id === selection.id);
    const result = answer.results[index];
    if (entry === undefined || result === undefined || result.error !== null) {
      failed.push(entry?.name ?? selection.id);
      return;
    }
    layers.push({
      key: selection.key,
      color: selection.color,
      pane: entry.render.pane,
      style: entry.render.style,
      range: entry.render.range,
      levels: entry.render.levels,
      autoscale: entry.render.autoscale,
      lines: entry.lines.map((l) => ({ key: l.key, label: fillLabel(l.label, result.params), style: l.style })),
      result: {
        lines: result.lines,
        markers: result.markers?.map((m) => ({ time: epoch(m.time), label: m.label, price: m.price })) ?? null,
        zones: result.zones?.map((z) => ({ from: epoch(z.from), to: z.to === null ? null : epoch(z.to), top: z.top, bottom: z.bottom, direction: z.direction })) ?? null,
        levels: result.levels?.map((l) => ({ from: epoch(l.from), price: l.price, label: l.label })) ?? null,
      },
    });
  });
  return { times: answer.times.map(epoch), layers, failed };
}

/** "EMA {period}" with the params the archive resolved. */
export function fillLabel(template: string, params: Record<string, number>): string {
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(params[name] ?? ""));
}

export function defaultParams(entry: CatalogueEntry): Record<string, number> {
  return Object.fromEntries(entry.params.map((p) => [p.name, p.default]));
}

let counter = 0;
export const newKey = (): string => `ind-${Date.now().toString(36)}-${(counter += 1)}`;

const storageKey = (symbol: string) => `tradingcenter.indicators.${symbol}`;

export async function loadSelections(store: KeyValue, symbol: string): Promise<Selection[]> {
  try {
    const parsed: unknown = JSON.parse((await store.get(storageKey(symbol))) ?? "[]");
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((s): s is Selection => typeof s === "object" && s !== null && typeof (s as Selection).id === "string" && typeof (s as Selection).key === "string");
  } catch {
    return [];
  }
}

export async function saveSelections(store: KeyValue, symbol: string, selections: Selection[]): Promise<void> {
  await store.set(storageKey(symbol), JSON.stringify(selections));
}
