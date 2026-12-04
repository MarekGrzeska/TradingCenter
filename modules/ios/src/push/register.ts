// The phone's registration for pushes: after sign-in (admin only — only an admin has alerts), withdrawn on sign-out so a phone
// that was signed out is not told what its former owner's rules say. The id the workbench gave is kept to withdraw it by.
import * as Notifications from "expo-notifications";
import type { Http } from "../api/http.ts";
import type { components } from "../data/contract.alerts.generated.ts";
import { deviceStorage, type KeyValue } from "../storage.ts";

type Device = components["schemas"]["DeviceOut"];
const DEVICE_KEY = "tradingcenter.push.deviceId";

export interface PushOptions {
  appVersion: string;
  /** APNs sandbox for a development build, production for a store or TestFlight one. */
  environment: "sandbox" | "production";
  store?: KeyValue;
}

/** Asks for permission if it has not been asked, reads the device token and registers it. Resolves to the device, or null when the
 *  operator said no or the phone has no token; a refusal by the server is thrown for the caller to leave unreported (pushes are optional). */
export async function registerDevice(http: Http, options: PushOptions): Promise<Device | null> {
  const store = options.store ?? deviceStorage;
  let status = (await Notifications.getPermissionsAsync()).status;
  if (status !== "granted") status = (await Notifications.requestPermissionsAsync()).status;
  if (status !== "granted") return null;
  const token = await Notifications.getDevicePushTokenAsync();
  if (typeof token.data !== "string") return null;
  const device = await http.json<Device>("/alerts/devices", { method: "POST", body: { token: token.data, environment: options.environment, app_version: options.appVersion } });
  await store.set(DEVICE_KEY, String(device.id));
  return device;
}

/** Withdraws this phone's registration. Never throws: signing out must not wait on, or fail for, the network. */
export async function unregisterDevice(http: Http, store: KeyValue = deviceStorage): Promise<void> {
  try {
    const id = await store.get(DEVICE_KEY);
    if (id === null) return;
    await http.json<unknown>(`/alerts/devices/${id}`, { method: "DELETE" });
    await store.set(DEVICE_KEY, "");
  } catch {
    // The server drops a dead token itself on the first failed push.
  }
}
