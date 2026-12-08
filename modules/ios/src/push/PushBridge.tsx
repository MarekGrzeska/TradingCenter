// Mounted once inside the signed-in app: registers this phone for pushes (admins only — only they have alerts) and takes a tap
// on a push to the screen its link names. Pushes are optional: nothing here may break the app when they are refused.
import * as Notifications from "expo-notifications";
import { useRouter } from "expo-router";
import { useEffect } from "react";
import { openRule } from "../alerts/ruleTarget.ts";
import { useApp } from "../app-context.tsx";
import { openArtifact } from "../artifacts/artifactTarget.ts";
import { showOnChart } from "../market/chartTarget.ts";
import { parsePushLink, type PushLink } from "./links.ts";
import { registerDevice } from "./register.ts";

/** The link a tapped push carried, wherever iOS put the custom payload. */
export function linkOf(response: Notifications.NotificationResponse | null): PushLink | null {
  if (response === null) return null;
  const request = response.notification.request;
  const trigger = request.trigger as { payload?: { link?: unknown } } | null;
  const data = request.content.data as { link?: unknown } | undefined;
  return parsePushLink(trigger?.payload?.link ?? data?.link);
}

export function PushBridge({ environment = "sandbox" }: { environment?: "sandbox" | "production" }) {
  const { workbench, me, appVersion } = useApp();
  const router = useRouter();
  const admin = me.roles.includes("admin");

  useEffect(() => {
    if (!admin) return;
    void registerDevice(workbench, { appVersion, environment }).catch(() => undefined);
  }, [admin, workbench, appVersion, environment]);

  useEffect(() => {
    const open = (link: PushLink | null) => {
      if (link === null) return;
      if (link.kind === "chart") {
        showOnChart({ symbol: link.symbol, resolution: link.resolution });
        router.navigate("/market");
      } else if (link.kind === "artifact") {
        openArtifact(link.artifactId);
        router.navigate("/archives");
      } else {
        if (link.kind === "rule") openRule(link.ruleId);
        router.navigate("/signals");
      }
    };
    // The push that launched the app, and every one tapped while it runs.
    void Notifications.getLastNotificationResponseAsync().then((r) => open(linkOf(r)), () => undefined);
    const subscription = Notifications.addNotificationResponseReceivedListener((r) => open(linkOf(r)));
    return () => subscription.remove();
  }, [router]);

  return null;
}
