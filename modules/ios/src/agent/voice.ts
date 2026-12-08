// A voice message (spec ios-app, "Głosówka w czacie na telefonie"): turned into text by the workbench and deleted from the
// phone whatever became of it. Above AgenticEnglish's 22 kHz/64 kb/s: trading jargon and tickers are what the model misheard.
import { AudioQuality, IOSOutputFormat, type RecordingOptions } from "expo-audio";
import { File } from "expo-file-system";

/** Five minutes: the recording stops itself and goes as if the operator had pressed Send. */
export const MAX_SECONDS = 300;
export const CONTENT_TYPE = "audio/mp4";

export const RECORDING_OPTIONS: RecordingOptions = {
  extension: ".m4a",
  sampleRate: 44_100,
  numberOfChannels: 1,
  bitRate: 128_000,
  isMeteringEnabled: false,
  android: { outputFormat: "mpeg4", audioEncoder: "aac" },
  ios: { outputFormat: IOSOutputFormat.MPEG4AAC, audioQuality: AudioQuality.HIGH },
  web: {},
};

/**
 * The recording as one part of the upload. The app fetches through `expo/fetch`, which reads a part's bytes itself and
 * refuses React Native's `{ uri, name, type }` ("Unsupported FormDataPart implementation"); name and type ride beside.
 */
export function recordingPart(uri: string, read: (at: string) => Promise<Uint8Array> = (at) => new File(at).bytes()) {
  return { name: "voice.m4a", type: CONTENT_TYPE, bytes: () => read(uri) };
}

export function deleteRecording(uri: string): void {
  try {
    const file = new File(uri);
    if (file.exists) file.delete();
  } catch {
    // Already gone.
  }
}

export const clock = (seconds: number): string => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
