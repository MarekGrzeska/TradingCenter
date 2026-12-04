// Where a push opens: the alerts package writes the address into the payload (`tradingcenter://chart/<instrument>?interval=` or
// `tradingcenter://signals/<fire id>`). Anything else is ignored — a push can only take the app to one of its own screens.
export type PushLink = { kind: "chart"; symbol: string; resolution: string | null } | { kind: "signals"; fireId: number };

export function parsePushLink(url: unknown): PushLink | null {
  if (typeof url !== "string") return null;
  const match = /^tradingcenter:\/\/(chart|signals)\/([^?#]+)(?:\?([^#]*))?$/.exec(url);
  if (match === null) return null;
  const [, kind, rest, query] = match;
  let target: string;
  try {
    target = decodeURIComponent(rest ?? "");
  } catch {
    return null;
  }
  if (kind === "signals") {
    const id = Number(target);
    return Number.isInteger(id) && id >= 0 ? { kind: "signals", fireId: id } : null;
  }
  if (target === "") return null;
  const interval = new URLSearchParams(query ?? "").get("interval");
  return { kind: "chart", symbol: target, resolution: interval };
}
