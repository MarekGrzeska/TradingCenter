// The microphone in the Agent tab: asks for permission, records, and on Send turns the file into text for `onText`; on
// Cancel throws it away. The file is deleted in every case, and the audio session allows recording only while recording.
import { getRecordingPermissionsAsync, requestRecordingPermissionsAsync, setAudioModeAsync, useAudioRecorder, useAudioRecorderState } from "expo-audio";
import { useEffect, useRef, useState } from "react";
import { deleteRecording, MAX_SECONDS, RECORDING_OPTIONS } from "./voice.ts";

export type VoicePhase = "idle" | "recording" | "transcribing";

export interface VoiceMessage {
  phase: VoicePhase;
  seconds: number;
  /** Why nothing was sent, in the operator's words; null when nothing went wrong. */
  problem: string | null;
  start(): Promise<void>;
  send(): Promise<void>;
  cancel(): Promise<void>;
}

export function useVoiceMessage(transcribe: (uri: string, signal: AbortSignal) => Promise<string>, onText: (text: string) => void): VoiceMessage {
  const recorder = useAudioRecorder(RECORDING_OPTIONS);
  const status = useAudioRecorderState(recorder, 250);
  const [phase, setPhase] = useState<VoicePhase>("idle");
  const [problem, setProblem] = useState<string | null>(null);
  const stopping = useRef(false);
  const aborter = useRef<AbortController | null>(null);

  const stop = async (): Promise<string | null> => {
    stopping.current = true;
    try {
      await recorder.stop();
    } finally {
      stopping.current = false;
      await setAudioModeAsync({ allowsRecording: false }).catch(() => undefined);
    }
    return recorder.uri;
  };

  const send = async () => {
    setPhase("transcribing");
    const uri = await stop().catch(() => null);
    if (uri === null) {
      setPhase("idle");
      return;
    }
    const controller = new AbortController();
    aborter.current = controller;
    try {
      const text = await transcribe(uri, controller.signal);
      if (!controller.signal.aborted) onText(text);
    } catch (error) {
      if (!controller.signal.aborted) setProblem(`Głosówka nie poszła: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      deleteRecording(uri);
      if (!controller.signal.aborted) setPhase("idle");
    }
  };

  // Stopped without the operator: the five-minute limit, or iOS took the microphone (a call). It goes as if sent.
  useEffect(() => {
    if (phase !== "recording" || status.isRecording || stopping.current || status.durationMillis === 0) return;
    void send();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase, status.isRecording]);

  useEffect(() => () => aborter.current?.abort(), []);

  return {
    phase,
    seconds: phase === "recording" ? Math.floor(status.durationMillis / 1000) : 0,
    problem,
    async start() {
      setProblem(null);
      try {
        const current = await getRecordingPermissionsAsync();
        const permission = current.granted ? current : await requestRecordingPermissionsAsync();
        if (!permission.granted) {
          setProblem("Brak zgody na mikrofon. Włączysz ją w Ustawieniach → TradingCenter.");
          return;
        }
        await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
        await recorder.prepareToRecordAsync();
        recorder.record({ forDuration: MAX_SECONDS });
        setPhase("recording");
      } catch {
        await setAudioModeAsync({ allowsRecording: false }).catch(() => undefined);
        setProblem("Nagrywanie nie ruszyło.");
      }
    },
    send,
    async cancel() {
      const uri = await stop().catch(() => null);
      if (uri !== null) deleteRecording(uri);
      setPhase("idle");
    },
  };
}
