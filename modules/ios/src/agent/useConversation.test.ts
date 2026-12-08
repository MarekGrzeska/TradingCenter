import { act, renderHook, waitFor } from "@testing-library/react-native";
import type { AgentApi, AgentMessage, AgentModel, AgentStreamEvent } from "./api.ts";
import { useConversation } from "./useConversation.ts";

const session = { id: 1, title: "Rozmowa", currentModelId: "m", engine: "api" as const, lastActiveAt: new Date(0) };
const message = (id: number, role: "operator" | "agent", content: string): AgentMessage => ({ id, role, content, incomplete: false, stopped: false, createdAt: new Date(0), toolCalls: [] });

function fakeApi(over: Partial<AgentApi> & { turn?: AgentStreamEvent[]; transcripts?: AgentMessage[][] }): AgentApi {
  const transcripts = [...(over.transcripts ?? [[]])];
  return {
    listModels: async () => [{ id: "m", displayName: "Model", costRank: 1, engine: "api", available: true }],
    listSessions: async () => [session],
    createSession: async () => session,
    setModel: async () => session,
    listMessages: async () => (transcripts.length > 1 ? (transcripts.shift() as AgentMessage[]) : (transcripts[0] ?? [])),
    sendMessage: async () =>
      (async function* () {
        for (const event of over.turn ?? []) yield event;
      })(),
    stop: async () => undefined,
    transcribe: async () => "",
    ...over,
  };
}
const now = async () => undefined;

describe("useConversation", () => {
  it("shows the reply as it streams and then the transcript the workbench recorded", async () => {
    const api = fakeApi({
      turn: [{ kind: "fragment", text: "Cze" }, { kind: "fragment", text: "ść" }, { kind: "complete", incomplete: false }],
      transcripts: [[message(1, "operator", "hej"), message(2, "agent", "Cześć")]],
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
      transcripts: [operatorOnly, operatorOnly, [...operatorOnly, message(2, "agent", "Cześć, to cała odpowiedź")]],
    });
    const { result } = await renderHook(() => useConversation(api, now));
    await waitFor(() => expect(result.current.loading).toBe(false));

    await act(async () => result.current.send("hej"));

    await waitFor(() => expect(result.current.messages.at(-1)?.content).toBe("Cześć, to cała odpowiedź"));
    expect(result.current.catchingUp).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("tells the operator when the reply never arrived instead of waiting for ever", async () => {
    const api = fakeApi({ turn: [], transcripts: [[message(1, "operator", "hej")]] });
    const { result } = await renderHook(() => useConversation(api, now));
    await waitFor(() => expect(result.current.loading).toBe(false));

    await act(async () => result.current.send("hej"));

    await waitFor(() => expect(result.current.error).toMatch(/nie dotarła/), { timeout: 20000 });
  }, 30000);

  const threeModels = async (): Promise<AgentModel[]> => [
    { id: "m", displayName: "Model", costRank: 1, engine: "api", available: true },
    { id: "sol", displayName: "Sol", costRank: 2, engine: "api", available: true },
    { id: "claude-code", displayName: "Claude Code · serwer", costRank: 3, engine: "claude_code", available: true },
  ];

  it("chooses Claude Code for a new conversation, and back on the API returns to the model picked before", async () => {
    const api = fakeApi({ listModels: threeModels });
    const { result } = await renderHook(() => useConversation(api, now));
    await waitFor(() => expect(result.current.loading).toBe(false));
    await act(async () => result.current.startNew());
    await act(async () => result.current.chooseModel("sol"));

    await act(async () => result.current.chooseEngine("claude_code"));
    expect(result.current.modelId).toBe("claude-code");
    await act(async () => result.current.chooseEngine("api"));

    expect(result.current.modelId).toBe("sol");
    expect(result.current.engineLocked).toBe(false);
  });

  it("keeps an existing conversation in the mode it was started in", async () => {
    const setModel = jest.fn(async (_id: number, modelId: string) => ({ ...session, currentModelId: modelId }));
    const api = fakeApi({ listModels: threeModels, setModel });
    const { result } = await renderHook(() => useConversation(api, now));
    await waitFor(() => expect(result.current.loading).toBe(false));
    await act(async () => result.current.open(1));

    await act(async () => result.current.chooseEngine("claude_code"));

    expect(result.current.engineLocked).toBe(true);
    expect(result.current.engine).toBe("api");
    expect(setModel).not.toHaveBeenCalled();
  });

  it("starts a conversation only when the first message is written", async () => {
    const createSession = jest.fn(async () => session);
    const api = fakeApi({ listSessions: async () => [], createSession, turn: [{ kind: "complete", incomplete: false }], transcripts: [[]] });
    const { result } = await renderHook(() => useConversation(api, now));
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(createSession).not.toHaveBeenCalled();

    await act(async () => result.current.send("pierwsza"));

    await waitFor(() => expect(createSession).toHaveBeenCalledTimes(1));
  });

  it("leaves a turn still streaming to the workbench: nothing of it reaches the conversation opened next", async () => {
    let release: () => void = () => undefined;
    const held = new Promise<void>((resolve) => (release = resolve));
    const stop = jest.fn(async () => undefined);
    const api = fakeApi({
      stop,
      listSessions: async () => [session, { ...session, id: 2, title: "Inna" }],
      listMessages: async (id) => (id === 2 ? [message(20, "agent", "rozmowa B")] : [message(10, "agent", "rozmowa A")]),
      sendMessage: async () =>
        (async function* () {
          yield { kind: "fragment", text: "z A" } as AgentStreamEvent;
          await held;
          yield { kind: "complete", incomplete: false } as AgentStreamEvent;
        })(),
    } as Partial<AgentApi>);
    const { result } = await renderHook(() => useConversation(api, now));
    await waitFor(() => expect(result.current.loading).toBe(false));
    await act(async () => result.current.open(1));
    await act(async () => result.current.send("pytanie"));
    await waitFor(() => expect(result.current.streaming?.text).toBe("z A"));

    await act(async () => result.current.open(2));
    await act(async () => release());

    await waitFor(() => expect(result.current.messages.map((m) => m.content)).toEqual(["rozmowa B"]));
    expect(result.current.streaming).toBeNull();
    await act(async () => result.current.stop());
    expect(stop).not.toHaveBeenCalled();
  });

  it("reads a conversation afresh every time it is entered, and drops a read that came back too late", async () => {
    const answers: Record<number, ((m: AgentMessage[]) => void)[]> = { 1: [], 2: [] };
    const api = fakeApi({
      listSessions: async () => [session, { ...session, id: 2 }],
      listMessages: (id) => new Promise<AgentMessage[]>((resolve) => answers[id]?.push(resolve)),
    });
    const { result } = await renderHook(() => useConversation(api, now));
    await waitFor(() => expect(result.current.loading).toBe(false));

    await act(async () => result.current.open(1));
    await act(async () => result.current.open(2));
    await act(async () => answers[2]?.[0]?.([message(2, "agent", "B")]));
    await act(async () => answers[1]?.[0]?.([message(1, "agent", "A, za późno")]));
    expect(result.current.messages.map((m) => m.content)).toEqual(["B"]);

    await act(async () => result.current.open(2));
    expect(answers[2]).toHaveLength(2);
  });
});
