import { fireEvent, screen } from "@testing-library/react-native";
import { fakeHttp, renderScreen } from "../../test/render.tsx";
import { AgentScreen } from "./AgentScreen.tsx";

const toolCall = (name: string, outcome = "ok") => ({ round_index: 0, position: 0, tool_name: name, arguments: {}, outcome, result_text: "gotowe", duration_ms: 5, source: "module" });
const msg = (id: number, role: string, content: string, tool_calls: unknown[] = []) => ({ id, role, content, created_at: "2026-12-04T10:00:00Z", incomplete: false, stopped: false, model_id: null, prompt_version: null, tool_calls });

const claudeCode = { id: "claude-code", display_name: "Claude Code · serwer", cost_rank: 2, input_rate_per_1m: "0", output_rate_per_1m: "0", engine: "claude_code", available: false };

function workbench(messages: unknown[], extraModels: unknown[] = []) {
  return fakeHttp({
    "/models": [{ id: "m", display_name: "Model", cost_rank: 1, input_rate_per_1m: "1", output_rate_per_1m: "1" }, ...extraModels],
    "PATCH /sessions/1": { id: 1, title: "Rozmowa o US100", current_model_id: "claude-code", created_at: "2026-12-04T10:00:00Z", last_active_at: "2026-12-04T10:00:00Z" },
    "/sessions": [{ id: 1, title: "Rozmowa o US100", current_model_id: "m", created_at: "2026-12-04T10:00:00Z", last_active_at: "2026-12-04T10:00:00Z" }],
    "/sessions/1/messages": messages,
  });
}

/** The tab opens on the list; a conversation is entered from it. */
const enter = async () => fireEvent.press(await screen.findByRole("button", { name: "Rozmowa o US100" }));

describe("AgentScreen", () => {
  it("opens on the list of conversations, enters one with its transcript, formatted, and comes back to a list read again", async () => {
    const http = workbench([msg(1, "operator", "Co z US100?"), msg(2, "agent", "To jest **ważne**")]);
    const listReads = () => http.calls.filter((c) => c.path === "/sessions").length;
    await renderScreen(<AgentScreen />, { workbench: http });
    expect(screen.queryByLabelText("Wiadomość")).toBeNull();

    await enter();

    expect(await screen.findByText("Co z US100?")).toBeTruthy();
    expect(screen.getByText("ważne")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Model" })).toBeTruthy();
    const before = listReads();
    await fireEvent.press(screen.getByRole("button", { name: "Wróć do rozmów" }));
    expect(await screen.findByRole("button", { name: "Nowa rozmowa" })).toBeTruthy();
    expect(listReads()).toBeGreaterThan(before);
  });

  it("offers 'show on chart' on a reply that set the chart, and takes the operator to it", async () => {
    const navigate = jest.fn();
    (globalThis as { navigate?: unknown }).navigate = navigate;
    await renderScreen(<AgentScreen />, { workbench: workbench([msg(2, "agent", "Ustawiłem wykres", [toolCall("set_chart")])]) });
    await enter();

    await fireEvent.press(await screen.findByRole("button", { name: "Pokaż na wykresie" }));

    expect(navigate).toHaveBeenCalledWith("/market");
  });

  it("offers it on no other reply, nor on a set_chart the module refused", async () => {
    await renderScreen(<AgentScreen />, { workbench: workbench([msg(2, "agent", "Odmowa", [toolCall("set_chart", "refused")]), msg(3, "agent", "Zwykła", [toolCall("get_candles")])]) });
    await enter();
    await screen.findByText("Zwykła");

    expect(screen.queryByRole("button", { name: "Pokaż na wykresie" })).toBeNull();
  });

  it("in Claude Code mode trades the model picker for whether the agent on the server is connected", async () => {
    await renderScreen(<AgentScreen />, { workbench: workbench([], [claudeCode]) });
    await fireEvent.press(await screen.findByRole("button", { name: "Nowa rozmowa" }));

    await fireEvent.press(await screen.findByRole("radio", { name: "Claude Code" }));

    expect(await screen.findByText("Claude Code na serwerze nie jest połączony")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Model" })).toBeNull();
  });

  it("marks a past conversation with its mode, and entered it cannot be switched to the other", async () => {
    const http = workbench([], [claudeCode]);
    await renderScreen(<AgentScreen />, { workbench: http });
    expect(await screen.findByText("API")).toBeTruthy();

    await enter();
    await fireEvent.press(await screen.findByRole("radio", { name: "Claude Code" }));

    expect(screen.getByRole("radio", { name: "Claude Code" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Model" })).toBeTruthy();
    expect(http.calls.some((c) => c.method === "PATCH")).toBe(false);
  });

  it("offers the microphone, not Send, for an empty message", async () => {
    const http = workbench([]);
    await renderScreen(<AgentScreen />, { workbench: http });
    await enter();
    await screen.findByLabelText("Wiadomość");

    expect(screen.queryByRole("button", { name: "Wyślij" })).toBeNull();
    expect(screen.getByRole("button", { name: "Nagraj głosówkę" })).toBeTruthy();
    expect(http.calls.some((c) => c.method === "POST")).toBe(false);
  });

  describe("a voice message", () => {
    beforeEach(() => {
      (globalThis as { micGranted?: boolean; deletedFiles?: string[] }).micGranted = true;
      (globalThis as { deletedFiles?: string[] }).deletedFiles = [];
    });

    it("is transcribed, sent as the operator's text, and its file deleted from the phone", async () => {
      const sent: unknown[] = [];
      const http = workbench([]);
      const routes = http as unknown as { json: (path: string, init?: { method?: string; body?: unknown }) => Promise<unknown> };
      const json = routes.json;
      routes.json = async (path, init) => {
        if (path === "/transcriptions") {
          sent.push(init?.body);
          return { text: "pokaż US100 na H1", language: "pl" };
        }
        return json(path, init);
      };
      const raw = jest.fn(async () => new Response(""));
      http.raw = raw as typeof http.raw;
      await renderScreen(<AgentScreen />, { workbench: http });
      await enter();

      await fireEvent.press(await screen.findByRole("button", { name: "Nagraj głosówkę" }));
      await fireEvent.press(await screen.findByRole("button", { name: "Wyślij" }));

      expect(await screen.findByText("pokaż US100 na H1")).toBeTruthy();
      expect(sent[0]).toBeInstanceOf(FormData);
      expect(raw).toHaveBeenCalledWith("/sessions/1/messages", expect.objectContaining({ body: { content: "pokaż US100 na H1" } }));
      expect((globalThis as { deletedFiles?: string[] }).deletedFiles).toEqual(["file:///cache/voice.m4a"]);
    });

    it("says where to allow the microphone when it was refused, and sends nothing", async () => {
      (globalThis as { micGranted?: boolean }).micGranted = false;
      const http = workbench([]);
      await renderScreen(<AgentScreen />, { workbench: http });
      await enter();

      await fireEvent.press(await screen.findByRole("button", { name: "Nagraj głosówkę" }));

      expect(await screen.findByText(/Ustawieniach/)).toBeTruthy();
      expect(http.calls.some((c) => c.method === "POST")).toBe(false);
    });
  });
});
