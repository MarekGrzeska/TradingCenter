// Where a push opens: the alerts package writes the address into the payload (`tradingcenter://chart/<instrument>?interval=`,
// `tradingcenter://signals/<fire id>`, for a rule the agent wrote `tradingcenter://alerts/rules/<id>` and, once it is gone,
// `tradingcenter://alerts`, for a run's artifact `tradingcenter://artifacts/<id>` or the list). Anything else is ignored — a
// push can only take the app to one of its own screens.
export type PushLink =
  | { kind: "chart"; symbol: string; resolution: string | null }
  | { kind: "signals"; fireId: number }
  | { kind: "rule"; ruleId: number | null }
  | { kind: "artifact"; artifactId: number | null };

export function parsePushLink(url: unknown): PushLink | null {
  if (typeof url !== "string") return null;
  if (url === "tradingcenter://alerts") return { kind: "rule", ruleId: null };
  const rule = /^tradingcenter:\/\/alerts\/rules\/(\d+)$/.exec(url);
  if (rule !== null) return { kind: "rule", ruleId: Number(rule[1]) };
  if (url === "tradingcenter://artifacts") return { kind: "artifact", artifactId: null };
  const artifact = /^tradingcenter:\/\/artifacts\/(\d+)$/.exec(url);
  if (artifact !== null) return { kind: "artifact", artifactId: Number(artifact[1]) };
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
