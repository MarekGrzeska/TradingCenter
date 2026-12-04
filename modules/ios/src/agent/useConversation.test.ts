import { act, renderHook, waitFor } from "@testing-library/react-native";
import type { AgentApi, AgentMessage, AgentStreamEvent } from "./api.ts";
import { useConversation } from "./useConversation.ts";

const session = { id: 1, title: "Rozmowa", currentModelId: "m", lastActiveAt: new Date(0) };
const message = (id: number, role: "operator" | "agent", content: string): AgentMessage => ({ id, role, content, incomplete: false, stopped: false, createdAt: new Date(0), toolCalls: [] });

function fakeApi(over: Partial<AgentApi> & { turn?: AgentStreamEvent[]; transcripts?: AgentMessage[][] }): AgentApi {
  const transcripts = [...(over.transcripts ?? [[]])];
  return {
    listModels: async () => [{ id: "m", displayName: "Model", costRank: 1 }],
    listSessions: async () => [session],
    createSession: async () => session,
    setModel: async () => session,
    listMessages: async () => (transcripts.length > 1 ? (transcripts.shift() as AgentMessage[]) : (transcripts[0] ?? [])),
    sendMessage: async () =>
      (async function* () {
        for (const event of over.turn ?? []) yield event;
      })(),
    stop: async () => undefined,
    ...over,
  };
}
const now = async () => undefined;

describe("useConversation", () => {
  it("shows the reply as it streams and then the transcript the workbench recorded", async () => {
    const api = fakeApi({
      turn: [{ kind: "fragment", text: "Cze" }, { kind: "fragment", text: "ść" }, { kind: "complete", incomplete: false }],
      transcripts: [[], [message(1, "operator", "hej"), message(2, "agent", "Cześć")]],
    });
    const { result } = await renderHook(() => useConversation(api, now));
    await waitFor(() => expect(result.current.loading).toBe(false));

    await act(async () => result.current.send("hej"));

    await waitFor(() => expect(result.current.messages.map((m) => m.content)).toEqual(["hej", "Cześć"]));
    expect(result.current.streaming).toBeNull();
  });

  it("reads the reply from the transcript when the stream is lost mid-turn, until the agent's message is there", async () => {
    const operatorOnly = [message(1, "operator", "hej")];
    const api = fakeApi({
      turn: [{ kind: "fragment", text: "Cze" }],
      transcripts: [[], operatorOnly, operatorOnly, [...operatorOnly, message(2, "agent", "Cześć, to cała odpowiedź")]],
    });
    const { result } = await renderHook(() => useConversation(api, now));
    await waitFor(() => expect(result.current.loading).toBe(false));

    await act(async () => result.current.send("hej"));

    await waitFor(() => expect(result.current.messages.at(-1)?.content).toBe("Cześć, to cała odpowiedź"));
    expect(result.current.catchingUp).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("tells the operator when the reply never arrived instead of waiting for ever", async () => {
    const api = fakeApi({ turn: [], transcripts: [[], [message(1, "operator", "hej")]] });
    const { result } = await renderHook(() => useConversation(api, now));
    await waitFor(() => expect(result.current.loading).toBe(false));

    await act(async () => result.current.send("hej"));

    await waitFor(() => expect(result.current.error).toMatch(/nie dotarła/), { timeout: 20000 });
  }, 30000);

  it("starts a conversation only when the first message is written", async () => {
    const createSession = jest.fn(async () => session);
    const api = fakeApi({ listSessions: async () => [], createSession, turn: [{ kind: "complete", incomplete: false }], transcripts: [[]] });
    const { result } = await renderHook(() => useConversation(api, now));
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(createSession).not.toHaveBeenCalled();

    await act(async () => result.current.send("pierwsza"));

    await waitFor(() => expect(createSession).toHaveBeenCalledTimes(1));
  });
});
