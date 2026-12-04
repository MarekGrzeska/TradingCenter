// The agent's drawings as the phone reads and corrects them: the same routes as the terminal's chart panel
// (`/agent/drawings`), mapped to the page's vocabulary in epoch seconds.
import type { Http } from "../api/http.ts";
import type { components } from "../data/contract.agent.generated.ts";
import type { DrawingItem } from "./bridge.ts";

type Wire = components["schemas"];

export type Drawing = DrawingItem & { symbol: string; hidden: boolean };

const epoch = (iso: string): number => Math.floor(Date.parse(iso) / 1000);
const epochOrNull = (iso: string | null | undefined): number | null => (iso == null ? null : epoch(iso));

/** A shape this app has no drawing for is dropped, not thrown on: one unknown object must not take the list down. */
export function toDrawing(raw: Wire["ChartDrawingOut"]): Drawing | null {
  const kind: string = raw.geometry.kind;
  let geometry: DrawingItem["geometry"];
  if (kind === "level") {
    const level = raw.geometry as Wire["ChartLevelOut"];
    geometry = { kind: "level", price: level.price, at: epochOrNull(level.at) };
  } else if (kind === "zone") {
    const zone = raw.geometry as Wire["ChartZoneOut"];
    geometry = { kind: "zone", top: zone.top, bottom: zone.bottom, from: epochOrNull(zone.from), to: epochOrNull(zone.to) };
  } else if (kind === "trendline") {
    const line = raw.geometry as Wire["ChartTrendlineOut"];
    geometry = { kind: "trendline", a: { time: epoch(line.a.time), price: line.a.price }, b: { time: epoch(line.b.time), price: line.b.price } };
  } else {
    return null;
  }
  return { id: raw.id, symbol: raw.symbol, label: raw.label, color: raw.color, hidden: raw.hidden ?? false, geometry };
}

export interface DrawingsApi {
  list(symbol: string, signal: AbortSignal): Promise<Drawing[]>;
  patch(id: number, patch: Wire["PatchDrawingIn"]): Promise<Drawing>;
  remove(id: number): Promise<void>;
}

export function createDrawingsApi(http: Http): DrawingsApi {
  return {
    async list(symbol, signal) {
      const raw = await http.json<Wire["ChartDrawingOut"][]>(`/agent/drawings?symbol=${encodeURIComponent(symbol)}`, { signal });
      return raw.map(toDrawing).filter((d): d is Drawing => d !== null);
    },
    async patch(id, patch) {
      const drawing = toDrawing(await http.json<Wire["ChartDrawingOut"]>(`/agent/drawings/${id}`, { method: "PATCH", body: patch }));
      if (drawing === null) throw new Error(`drawing ${id} came back in a shape this app cannot draw`);
      return drawing;
    },
    async remove(id) {
      await http.json<unknown>(`/agent/drawings/${id}`, { method: "DELETE" });
    },
  };
}

export type PriceRole = "price" | "top" | "bottom" | "aPrice" | "bPrice";
export interface PriceField {
  role: PriceRole;
  label: string;
  value: number;
}

/** The prices a shape has, by the role each plays — the roles the module's PATCH accepts. */
export function priceFields(drawing: Pick<Drawing, "geometry">): PriceField[] {
  const g = drawing.geometry;
  if (g.kind === "level") return [{ role: "price", label: "Cena", value: g.price }];
  if (g.kind === "zone") return [{ role: "top", label: "Góra", value: g.top }, { role: "bottom", label: "Dół", value: g.bottom }];
  return [{ role: "aPrice", label: "Od", value: g.a.price }, { role: "bPrice", label: "Do", value: g.b.price }];
}

const WIRE_KEY: Record<PriceRole, "price" | "top" | "bottom" | "a_price" | "b_price"> = {
  price: "price",
  top: "top",
  bottom: "bottom",
  aPrice: "a_price",
  bPrice: "b_price",
};

export type EditResult = { ok: true; patch: Wire["PatchDrawingIn"] } | { ok: false; reason: string };

/** What the sheet's fields amount to as a patch — only what changed, and a refusal before anything is sent for a field that is not a number
 *  or a zone turned upside down (the module refuses the second too; this one says so without a round trip). */
export function editToPatch(drawing: Drawing, fields: Record<string, string>, label: string): EditResult {
  const patch: Wire["PatchDrawingIn"] = {};
  const next: Partial<Record<PriceRole, number>> = {};
  for (const field of priceFields(drawing)) {
    const text = (fields[field.role] ?? String(field.value)).trim().replace(",", ".");
    const value = Number(text);
    if (text === "" || !Number.isFinite(value)) return { ok: false, reason: `${field.label}: to nie jest liczba` };
    next[field.role] = value;
    if (value !== field.value) patch[WIRE_KEY[field.role]] = value;
  }
  if (drawing.geometry.kind === "zone" && (next.top ?? 0) <= (next.bottom ?? 0)) return { ok: false, reason: "Góra strefy musi być wyżej niż dół" };
  const trimmed = label.trim();
  if (trimmed !== (drawing.label ?? "")) patch.label = trimmed;
  return { ok: true, patch };
}
