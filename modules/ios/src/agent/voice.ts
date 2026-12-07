// A voice message (spec ios-app, "Głosówka w czacie na telefonie"): recorded as AgenticEnglish records one, turned into
// text by the workbench, and deleted from the phone whatever became of it.
import { AudioQuality, IOSOutputFormat, type RecordingOptions } from "expo-audio";
import { File } from "expo-file-system";

/** Five minutes: the recording stops itself and goes as if the operator had pressed Send. */
export const MAX_SECONDS = 300;
export const CONTENT_TYPE = "audio/mp4";

export const RECORDING_OPTIONS: RecordingOptions = {
  extension: ".m4a",
  sampleRate: 22_050,
  numberOfChannels: 1,
  bitRate: 64_000,
  isMeteringEnabled: false,
  android: { outputFormat: "mpeg4", audioEncoder: "aac" },
  ios: { outputFormat: IOSOutputFormat.MPEG4AAC, audioQuality: AudioQuality.MEDIUM },
  web: {},
};

export function deleteRecording(uri: string): void {
  try {
    const file = new File(uri);
    if (file.exists) file.delete();
  } catch {
    // Already gone.
  }
}

export const clock = (seconds: number): string => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
