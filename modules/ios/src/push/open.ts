// Where a link of the app's own takes the operator: a tapped push and a tapped artifact link in the conversation go the same
// way, so neither can reach a screen the other cannot.
import { openRule } from "../alerts/ruleTarget.ts";
import { openFire } from "../archives/fireTarget.ts";
import { openArtifact } from "../artifacts/artifactTarget.ts";
import { showOnChart } from "../market/chartTarget.ts";
import { parsePushLink, type PushLink } from "./links.ts";

export function openLink(link: PushLink | null, navigate: (path: "/market" | "/archives" | "/signals") => void): void {
  if (link === null) return;
  if (link.kind === "chart") {
    showOnChart({ symbol: link.symbol, resolution: link.resolution });
    navigate("/market");
  } else if (link.kind === "fire") {
    openFire(link.fireId);
    navigate("/archives");
  } else if (link.kind === "artifact") {
    openArtifact(link.artifactId);
    navigate("/archives");
  } else {
    if (link.kind === "rule") openRule(link.ruleId);
    navigate("/signals");
  }
}

/** An address from the conversation: only what `parsePushLink` knows goes anywhere. */
export const openAddress = (url: string, navigate: Parameters<typeof openLink>[1]): void => openLink(parsePushLink(url), navigate);
