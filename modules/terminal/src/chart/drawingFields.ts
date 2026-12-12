import type { AgentChartDrawing } from "../agent/agentApi";
import { formatInstant } from "../ui/formatTime";

/** The prices a shape has, by the role each plays — the same roles `PatchDrawingIn`
 *  accepts, so an edited field maps to its patch without a second table anywhere. */
export type PriceRole = "price" | "top" | "bottom" | "aPrice" | "bPrice";

export interface PriceField {
  role: PriceRole;
  label: string;
  value: number;
}

/** A span's moments, the only fields a shape with no price has. */
export type TimeRole = "start" | "end";

export interface TimeField {
  role: TimeRole;
  label: string;
  /** Epoch seconds. */
  value: number;
}

export function priceFields(drawing: AgentChartDrawing): PriceField[] {
  const geometry = drawing.geometry;
  if (geometry.kind === "level") return [{ role: "price", label: "Price", value: geometry.price }];
  if (geometry.kind === "zone") {
    return [
      { role: "top", label: "Top", value: geometry.top },
      { role: "bottom", label: "Bottom", value: geometry.bottom },
    ];
  }
  if (geometry.kind === "span") return [];
  return [
    { role: "aPrice", label: "From", value: geometry.a.price },
    { role: "bPrice", label: "To", value: geometry.b.price },
  ];
}

/** A single moment offers no end: the module refuses to give one an end, and a field that can only be refused
 *  is a form that lies. */
export function timeFields(drawing: AgentChartDrawing): TimeField[] {
  const geometry = drawing.geometry;
  if (geometry.kind !== "span") return [];
  const start: TimeField = { role: "start", label: "Start", value: geometry.start };
  return geometry.end === null ? [start] : [start, { role: "end", label: "End", value: geometry.end }];
}

export function shapeLabel(drawing: AgentChartDrawing): string {
  const kind = drawing.geometry.kind;
  if (kind === "trendline") return "trend line";
  if (kind === "span") return "time span";
  return kind;
}

/** The prices — or a span's moments — as one line, for a row's or a card's own summary, in reading order. */
export function priceSummary(drawing: AgentChartDrawing): string {
  const moments = timeFields(drawing);
  if (moments.length > 0) return moments.map((field) => formatInstant(field.value)).join(" – ");
  return priceFields(drawing)
    .map((field) => field.value)
    .join(" – ");
}
