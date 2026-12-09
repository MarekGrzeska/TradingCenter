// Mounted once inside the signed-in app: registers this phone for pushes (admins only — only they have alerts) and takes a tap
// on a push to the screen its link names. Pushes are optional: nothing here may break the app when they are refused.
import * as Notifications from "expo-notifications";
import { useRouter } from "expo-router";
import { useEffect } from "react";
import { AppState } from "react-native";
import { takePendingLink } from "../alarm/alarm.ts";
import { useApp } from "../app-context.tsx";
import { parsePushLink, type PushLink } from "./links.ts";
import { openLink } from "./open.ts";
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
    const open = (link: PushLink | null) => openLink(link, (path) => router.navigate(path));
    // The push that launched the app, and every one tapped while it runs.
    void Notifications.getLastNotificationResponseAsync().then((r) => open(linkOf(r)), () => undefined);
    const subscription = Notifications.addNotificationResponseReceivedListener((r) => open(linkOf(r)));
    // An alarm's "Otwórz" brings the app forward with its link left behind, not as a tapped notification.
    const fromAlarm = () => open(parsePushLink(takePendingLink()));
    fromAlarm();
    const foreground = AppState.addEventListener("change", (state) => state === "active" && fromAlarm());
    return () => {
      subscription.remove();
      foreground.remove();
    };
  }, [router]);

  return null;
}
