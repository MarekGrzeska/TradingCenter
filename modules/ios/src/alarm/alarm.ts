// The app's side of the alert alarm (modules/alarm): whether AlarmKit may ring, asking once, and the link the alarm's
// "Otwórz" button left. Absent native module (tests, an old build) reads as an iOS without AlarmKit.
import { requireOptionalNativeModule } from "expo";

export type AlarmState = "authorized" | "denied" | "undetermined" | "unsupported";

type Native = { state(): AlarmState; request(): Promise<AlarmState>; takePendingLink(): string | null };

const native = requireOptionalNativeModule<Native>("Alarm");

export const alarmState = (): AlarmState => native?.state() ?? "unsupported";

/** Asks only while undetermined; otherwise answers what already is. */
export const requestAlarm = async (): Promise<AlarmState> => (native === null ? "unsupported" : native.request());

export const takePendingLink = (): string | null => native?.takePendingLink() ?? null;
