/**
 * The microphone for a voice message (`terminal-agent-chat`, "Operator mówi do agenta zamiast pisać"): what the browser
 * records, handed over as one blob for the workbench to turn into text. Nothing here keeps it.
 */

/** Five minutes, as in AgenticEnglish: the recording stops itself and goes as if the operator had pressed Send. */
export const MAX_RECORDING_SECONDS = 300;

// The first one the browser records. Chrome and Firefox take opus; Safari only mp4.
const FORMATS = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4"];

export type MicErrorKind = "unsupported" | "denied" | "no-device" | "failed";

const MIC_MESSAGES: Record<MicErrorKind, string> = {
  unsupported: "This browser cannot record audio.",
  denied: "The browser refused the microphone — allow it in the site's settings.",
  "no-device": "No microphone was found.",
  failed: "The recording could not start.",
};

export class MicError extends Error {
  readonly kind: MicErrorKind;

  constructor(kind: MicErrorKind) {
    super(MIC_MESSAGES[kind]);
    this.kind = kind;
    this.name = "MicError";
  }
}

export interface Recording {
  /** Stops and resolves with what was said, as one blob. */
  stop(): Promise<Blob>;
  /** Stops and throws the audio away. */
  cancel(): void;
}

export function canRecord(): boolean {
  return typeof MediaRecorder !== "undefined" && typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia;
}

export async function startRecording(): Promise<Recording> {
  if (!canRecord()) throw new MicError("unsupported");
  let stream: MediaStream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (cause) {
    const name = (cause as { name?: string }).name;
    if (name === "NotAllowedError" || name === "SecurityError") throw new MicError("denied");
    if (name === "NotFoundError" || name === "OverconstrainedError") throw new MicError("no-device");
    throw new MicError("failed");
  }
  const mimeType = FORMATS.find((format) => MediaRecorder.isTypeSupported?.(format));
  const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
  const chunks: Blob[] = [];
  recorder.ondataavailable = (event) => {
    if (event.data.size > 0) chunks.push(event.data);
  };
  const release = () => stream.getTracks().forEach((track) => track.stop());
  recorder.start();

  return {
    stop() {
      return new Promise<Blob>((resolve) => {
        recorder.onstop = () => {
          release();
          resolve(new Blob(chunks, { type: recorder.mimeType || mimeType || "audio/webm" }));
        };
        recorder.stop();
      });
    },
    cancel() {
      recorder.onstop = release;
      if (recorder.state !== "inactive") recorder.stop();
      else release();
      chunks.length = 0;
    },
  };
}

/** The name the upload carries, so OpenAI can tell the container from its extension. */
export function fileNameFor(audio: Blob): string {
  if (audio.type.includes("ogg")) return "voice.ogg";
  if (audio.type.includes("mp4")) return "voice.m4a";
  return "voice.webm";
}
