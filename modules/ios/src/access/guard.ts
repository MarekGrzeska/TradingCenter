// Face ID in front of every write: a function the screens hand the action to, so none can reach the action without it, and a
// refusal or a cancel sends nothing (specs ios-accounts, ios-artifacts, ios-automations).
import * as LocalAuthentication from "expo-local-authentication";

export type Authenticate = (reason: string) => Promise<boolean>;

/** Face ID, or the device passcode where Face ID is not set up. False when the person cancels or fails. */
export const authenticateWithDevice: Authenticate = async (reason) => {
  const result = await LocalAuthentication.authenticateAsync({ promptMessage: reason, disableDeviceFallback: false });
  return result.success;
};

export class WriteBlocked extends Error {
  constructor(readonly why: "denied" | "offline") {
    super(why === "denied" ? "Nie potwierdzono tożsamości — nic nie wysłano." : "Brak sieci — tej akcji nie da się teraz wykonać.");
  }
}

/** Runs `action` only after the device confirmed the person and only while the network is there. */
export async function guardedWrite<T>(options: { reason: string; offline: boolean; authenticate?: Authenticate }, action: () => Promise<T>): Promise<T> {
  if (options.offline) throw new WriteBlocked("offline");
  const confirmed = await (options.authenticate ?? authenticateWithDevice)(options.reason);
  if (!confirmed) throw new WriteBlocked("denied");
  return action();
}
