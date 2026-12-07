import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { Composer } from "./ChatParts";

/**
 * A voice message in the composer (`terminal-agent-chat`, "Operator mówi do agenta zamiast pisać"): recorded, turned into
 * text and sent as a typed message would be — or thrown away, or refused by the browser, and then nothing is sent.
 */

class FakeRecorder {
  static isTypeSupported = (format: string) => format.startsWith("audio/webm");
  state: "inactive" | "recording" = "inactive";
  mimeType = "audio/webm;codecs=opus";
  ondataavailable: ((event: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;

  start() {
    this.state = "recording";
  }

  stop() {
    this.state = "inactive";
    this.ondataavailable?.({ data: new Blob(["voice"], { type: this.mimeType }) });
    this.onstop?.();
  }
}

const track = { stop: vi.fn() };
let getUserMedia: ReturnType<typeof vi.fn>;

beforeEach(() => {
  getUserMedia = vi.fn(async () => ({ getTracks: () => [track] }));
  vi.stubGlobal("MediaRecorder", FakeRecorder);
  Object.defineProperty(navigator, "mediaDevices", { value: { getUserMedia }, configurable: true });
});

afterEach(() => {
  vi.unstubAllGlobals();
  track.stop.mockClear();
});

function renderComposer(transcribe = vi.fn(async (_audio: Blob) => "pokaż US100 na H1")) {
  const onSend = vi.fn();
  render(<Composer onSend={onSend} onStop={() => {}} onTranscribe={transcribe} disabled={false} />);
  return { onSend, transcribe };
}

describe("a voice message", () => {
  it("is recorded, transcribed and sent as text", async () => {
    const { onSend, transcribe } = renderComposer();

    await userEvent.click(screen.getByRole("button", { name: "Record a voice message" }));
    expect(screen.getByRole("status", { name: "Recording a voice message" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() => expect(onSend).toHaveBeenCalledWith("pokaż US100 na H1"));
    expect(transcribe.mock.calls[0][0].type).toBe("audio/webm;codecs=opus");
    expect(track.stop).toHaveBeenCalled();
    expect(screen.getByRole("textbox", { name: "Message the agent" })).toBeInTheDocument();
  });

  it("is thrown away on Cancel and nothing is transcribed", async () => {
    const { onSend, transcribe } = renderComposer();

    await userEvent.click(screen.getByRole("button", { name: "Record a voice message" }));
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(transcribe).not.toHaveBeenCalled();
    expect(onSend).not.toHaveBeenCalled();
    expect(track.stop).toHaveBeenCalled();
  });

  it("says why when the browser refuses the microphone, and sends nothing", async () => {
    getUserMedia.mockRejectedValueOnce(Object.assign(new Error("no"), { name: "NotAllowedError" }));
    const { onSend } = renderComposer();

    await userEvent.click(screen.getByRole("button", { name: "Record a voice message" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("refused the microphone");
    expect(onSend).not.toHaveBeenCalled();
  });
});

describe("while the agent answers", () => {
  it("offers no microphone, only Stop", () => {
    render(<Composer onSend={() => {}} onStop={() => {}} onTranscribe={async () => ""} disabled />);

    expect(screen.queryByRole("button", { name: "Record a voice message" })).toBeNull();
    expect(screen.getByRole("button", { name: "Stop" })).toBeInTheDocument();
  });
});

describe("the five-minute limit", () => {
  it("stops the recording by itself and sends it, however often the panel re-renders", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const transcribe = vi.fn(async (_audio: Blob) => "długie pytanie");
      const onSend = vi.fn();
      const view = render(<Composer onSend={onSend} onStop={() => {}} onTranscribe={transcribe} disabled={false} />);
      await userEvent.click(screen.getByRole("button", { name: "Record a voice message" }));
      await screen.findByRole("status", { name: "Recording a voice message" });

      for (let minute = 0; minute < 5; minute++) {
        // A new `onSend` each time, as the panel hands one on every render.
        view.rerender(<Composer onSend={(text) => onSend(text)} onStop={() => {}} onTranscribe={transcribe} disabled={false} />);
        await vi.advanceTimersByTimeAsync(60_000);
      }

      await waitFor(() => expect(onSend).toHaveBeenCalledWith("długie pytanie"));
    } finally {
      vi.useRealTimers();
    }
  });
});
