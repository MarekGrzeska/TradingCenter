import { fireEvent, screen } from "@testing-library/react-native";
import { fakeHttp, renderScreen } from "../../test/render.tsx";
import { AgentScreen } from "./AgentScreen.tsx";

const toolCall = (name: string, outcome = "ok") => ({ round_index: 0, position: 0, tool_name: name, arguments: {}, outcome, result_text: "gotowe", duration_ms: 5, source: "module" });
const msg = (id: number, role: string, content: string, tool_calls: unknown[] = []) => ({ id, role, content, created_at: "2026-12-04T10:00:00Z", incomplete: false, stopped: false, model_id: null, prompt_version: null, tool_calls });

function workbench(messages: unknown[]) {
  return fakeHttp({
    "/agent/models": [{ id: "m", display_name: "Model", cost_rank: 1, input_rate_per_1m: "1", output_rate_per_1m: "1" }],
    "/agent/sessions": [{ id: 1, title: "Rozmowa o US100", current_model_id: "m", created_at: "2026-12-04T10:00:00Z", last_active_at: "2026-12-04T10:00:00Z" }],
    "/agent/sessions/1/messages": messages,
  });
}

describe("AgentScreen", () => {
  it("opens on the newest conversation with its transcript, formatted", async () => {
    await renderScreen(<AgentScreen />, { workbench: workbench([msg(1, "operator", "Co z US100?"), msg(2, "agent", "To jest **ważne**")]) });

    expect(await screen.findByText("Co z US100?")).toBeTruthy();
    expect(screen.getByText("ważne")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Rozmowy" })).toBeTruthy();
  });

  it("offers 'show on chart' on a reply that set the chart, and takes the operator to it", async () => {
    const navigate = jest.fn();
    (globalThis as { navigate?: unknown }).navigate = navigate;
    await renderScreen(<AgentScreen />, { workbench: workbench([msg(2, "agent", "Ustawiłem wykres", [toolCall("set_chart")])]) });

    await fireEvent.press(await screen.findByRole("button", { name: "Pokaż na wykresie" }));

    expect(navigate).toHaveBeenCalledWith("/market");
  });

  it("offers it on no other reply, nor on a set_chart the module refused", async () => {
    await renderScreen(<AgentScreen />, { workbench: workbench([msg(2, "agent", "Odmowa", [toolCall("set_chart", "refused")]), msg(3, "agent", "Zwykła", [toolCall("get_candles")])]) });
    await screen.findByText("Zwykła");

    expect(screen.queryByRole("button", { name: "Pokaż na wykresie" })).toBeNull();
  });

  it("sends nothing for an empty message", async () => {
    const http = workbench([]);
    await renderScreen(<AgentScreen />, { workbench: http });
    await screen.findByLabelText("Wiadomość");

    expect(screen.getByRole("button", { name: "Wyślij" }).props.accessibilityState.disabled).toBe(true);
    expect(http.calls.some((c) => c.method === "POST")).toBe(false);
  });
});
