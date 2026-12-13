import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createAgentActivityStore, type AgentActivityStore } from "../agent/agentActivity";
import type { AgentApi, AgentSession } from "../agent/agentApi";
import { createAgentChatStore, STORAGE_KEY } from "../agent/agentChatStore";
import type { DrawingsStore } from "../agent/drawingsStore";
import type { AgentStreamEvent } from "../agent/stream";
import { strategyInView } from "../agent/strategyInView";
import type { ArchiveAdmin } from "../data/source";
import { MarketDataError } from "../data/types";
import { LIST_VIEW_KEY } from "./listView";
import { StrategiesView } from "./StrategiesView";
import { Refused, type CostProfile, type Revision, type StrategiesApi, type StrategyItem } from "./strategiesApi";
import { UNLABELLED } from "../test/strategyLabels";

/**
 * The tab from the operator's seat: a strategy opens with its summary, an absent package says which setting enables it,
 * and a revision the agent saves after a turn replaces the editor's text only when nothing there is unsaved.
 */

const DOCUMENT = { schema: 1, name: "US100 pullback", symbol: "US100", timeframe: "HOUR", params: {} };

const item: StrategyItem = {
  id: 7,
  name: "US100 pullback",
  symbol: "US100",
  timeframe: "HOUR_4",
  latestRevision: 4,
  latestAuthor: "agent",
  changedAt: new Date("2026-10-25T10:00:00Z"),
  createdAt: new Date("2026-10-24T10:00:00Z"),
  archivedAt: null,
  trials: 3,
  conversationId: null,
  ...UNLABELLED,
};

const revision = (n: number, name = "US100 pullback"): Revision => ({
  strategyId: 7,
  n,
  document: { ...DOCUMENT, name },
  author: "agent",
  createdAt: new Date("2026-10-25T10:00:00Z"),
  summary: { name, sections: [{ title: "Instrument", lines: ["US100, decyzje na zamknięciu świecy h1."] }], hypothesis: "", notes: "" },
  execution: "MINUTE",
});

function fakeApi(overrides: Partial<StrategiesApi> = {}): StrategiesApi {
  return {
    health: vi.fn(async () => ({ queued: 0, running: 0, maxExecutionBars: 1_500_000 })),
    language: vi.fn(async () => ({
      schema_version: 1,
      sections: [],
      constructions: [],
      series: {},
      time: {},
      constants: {},
      position: {},
      history: {},
      resolutions: [],
      sessions: {},
      functions: [],
      indicators: [],
      max_bars: 5000,
    })),
    strategies: vi.fn(async () => [item]),
    revision: vi.fn(async (_id: number, n: number | null) => revision(n ?? 4)),
    detail: vi.fn(async () => ({ item, revision: revision(4) })),
    revisions: vi.fn(async () => []),
    changes: vi.fn(async () => []),
    validate: vi.fn(async () => ({ valid: true, problems: [], summary: revision(4).summary })),
    create: vi.fn(),
    save: vi.fn(),
    setArchived: vi.fn(),
    setConversation: vi.fn(async () => {}),
    draft: vi.fn(async () => null),
    discardDraft: vi.fn(async () => {}),
    costs: vi.fn(async () => null),
    putCosts: vi.fn(),
    costsFromBroker: vi.fn(async () => BROKER),
    runs: vi.fn(async () => []),
    run: vi.fn(),
    trades: vi.fn(),
    enqueue: vi.fn(),
    cancel: vi.fn(),
    ...overrides,
  } as StrategiesApi;
}

const BROKER: CostProfile = {
  costs: { spread: 0.3, slippage: 0, overnight_long: 0.000151992, overnight_short: -0.000069792, rollover_hour: 21 },
  source: "broker",
  fetchedAt: new Date("2026-10-25T09:00:00Z"),
};

async function* answered(): AsyncGenerator<AgentStreamEvent> {
  yield { kind: "fragment", text: "Zapisałem." };
  yield { kind: "complete", incomplete: false };
}

/** Just enough of the agent module for a conversation to start, carry a turn and end it. */
function fakeAgent() {
  const sessions: AgentSession[] = [];
  const api = {
    listModels: vi.fn(async () => []),
    listSessions: vi.fn(async () => sessions),
    createSession: vi.fn(async () => {
      const session = { id: 42, title: null, currentModelId: "luna", engine: "api" as const, createdAt: 0, lastActiveAt: 0 };
      sessions.push(session);
      return session;
    }),
    renameSession: vi.fn(async (id: number, title: string) => ({ ...sessions[0], id, title })),
    getMessages: vi.fn(async () => []),
    getUnclaimedToolCalls: vi.fn(async () => []),
    sendMessage: vi.fn(async () => answered()),
  } as unknown as AgentApi;
  return api;
}

const noDrawings = { refreshAll: async () => ({ added: 0, removed: 0 }) } as unknown as DrawingsStore;

function strategyChat(agent: AgentApi, activity: AgentActivityStore) {
  return createAgentChatStore(null, agent, async () => null, () => null, noDrawings, activity, strategyInView);
}

const pairs = { listPairs: vi.fn(async () => []) } as unknown as ArchiveAdmin;

describe("StrategiesView", () => {
  it("lists a strategy in the terminal's interval names and opens it with its summary", async () => {
    render(<MemoryRouter><StrategiesView api={fakeApi()} pairs={pairs} activity={createAgentActivityStore()} /></MemoryRouter>);

    const entry = await screen.findByRole("button", { name: /US100 pullback/ });
    expect(entry).toHaveTextContent("h4");
    expect(entry).not.toHaveTextContent("HOUR_4");
    expect(entry).toHaveTextContent("agent");
    await userEvent.click(entry);

    expect(await screen.findByText("US100, decyzje na zamknięciu świecy h1.")).toBeInTheDocument();
    expect(strategyInView()).toEqual({ strategyId: 7, revision: 4, draft: null });
  });

  it("opens the strategy a link names with ?strategy=", async () => {
    render(
      <MemoryRouter initialEntries={["/strategies?strategy=7"]}>
        <StrategiesView api={fakeApi()} pairs={pairs} activity={createAgentActivityStore()} />
      </MemoryRouter>,
    );

    expect(await screen.findByText("US100, decyzje na zamknięciu świecy h1.")).toBeInTheDocument();
  });

  it("names the setting when the workbench has no strategies package", async () => {
    const absent = fakeApi({
      health: vi.fn(async () => {
        throw new MarketDataError("not-found", "Not Found");
      }),
    });
    render(<MemoryRouter><StrategiesView api={absent} pairs={pairs} activity={createAgentActivityStore()} /></MemoryRouter>);

    expect(await screen.findByText("STRATEGIES_DATABASE_URL")).toBeInTheDocument();
  });

  it("takes the agent's revision after a turn, and says the agent saved it", async () => {
    const activity = createAgentActivityStore();
    const api = fakeApi();
    render(<MemoryRouter><StrategiesView api={api} pairs={pairs} activity={activity} /></MemoryRouter>);
    await userEvent.click(await screen.findByRole("button", { name: /US100 pullback/ }));
    await screen.findByText(/rewizja 4/);

    vi.mocked(api.revision).mockImplementation(async () => revision(5, "with a tighter stop"));
    activity.turnFinished();

    expect(await screen.findByText("Agent zapisał rewizję 5.")).toBeInTheDocument();
    await waitFor(() => expect(strategyInView()).toEqual({ strategyId: 7, revision: 5, draft: null }));
  });

  it("sends from the strategy's own chat with the strategy on screen, and leaves the panel as it was", async () => {
    const activity = createAgentActivityStore();
    const agent = fakeAgent();
    const api = fakeApi();
    render(<MemoryRouter><StrategiesView api={api} pairs={pairs} activity={activity} chat={strategyChat(agent, activity)} /></MemoryRouter>);
    await userEvent.click(await screen.findByRole("button", { name: /US100 pullback/ }));
    await screen.findByText(/rewizja 4/);

    const chat = screen.getByRole("complementary", { name: "Czat strategii" });
    await userEvent.type(within(chat).getByRole("textbox"), "Zaostrz stop{Enter}");

    await waitFor(() => expect(agent.sendMessage).toHaveBeenCalled());
    expect(vi.mocked(agent.sendMessage).mock.calls[0][4]).toEqual({ strategyId: 7, revision: 4, draft: null });
    // The conversation this chat started belongs to the strategy, under its name.
    await waitFor(() => expect(api.setConversation).toHaveBeenCalledWith(7, 42, expect.anything()));
    expect(agent.renameSession).toHaveBeenCalledWith(42, "US100 pullback", expect.anything());
    expect(localStorage.getItem(STORAGE_KEY)).toBeNull();
  });

  it("gives the strategy a new conversation when its own answers 404", async () => {
    const activity = createAgentActivityStore();
    const agent = fakeAgent();
    vi.mocked(agent.getMessages).mockImplementation(async (id: number) => {
      if (id === 27) throw new MarketDataError("not-found", "no such session");
      return [];
    });
    const api = fakeApi({ detail: vi.fn(async () => ({ item: { ...item, conversationId: 27 }, revision: revision(4) })) });
    render(<MemoryRouter><StrategiesView api={api} pairs={pairs} activity={activity} chat={strategyChat(agent, activity)} /></MemoryRouter>);
    await userEvent.click(await screen.findByRole("button", { name: /US100 pullback/ }));
    await screen.findByText(/rewizja 4/);

    const chat = screen.getByRole("complementary", { name: "Czat strategii" });
    await userEvent.type(within(chat).getByRole("textbox"), "Wytłumacz{Enter}");

    await waitFor(() => expect(api.setConversation).toHaveBeenCalledWith(7, 42, expect.anything()));
    expect(screen.queryByText(/no such session/)).not.toBeInTheDocument();
  });

  it("gives a strategy the agent created from the chat the conversation it was created in", async () => {
    const activity = createAgentActivityStore();
    const agent = fakeAgent();
    const created: StrategyItem = { ...item, id: 8, name: "EURUSD breakout", changedAt: new Date("2026-10-25T11:00:00Z") };
    const api = fakeApi({
      strategies: vi.fn(async () => [item]),
      detail: vi.fn(async () => ({ item: created, revision: { ...revision(1, "EURUSD breakout"), strategyId: 8 } })),
    });
    render(<MemoryRouter><StrategiesView api={api} pairs={pairs} activity={activity} chat={strategyChat(agent, activity)} /></MemoryRouter>);
    await userEvent.click(await screen.findByRole("button", { name: "Nowa…" }));

    vi.mocked(api.strategies).mockImplementation(async () => [item, created]);
    const chat = screen.getByRole("complementary", { name: "Czat strategii" });
    await userEvent.type(within(chat).getByRole("textbox"), "Wybicie z zakresu na EURUSD{Enter}");

    expect(await screen.findByText("Agent utworzył tę strategię.")).toBeInTheDocument();
    await waitFor(() => expect(api.setConversation).toHaveBeenCalledWith(8, 42, expect.anything()));
    expect(api.setConversation).toHaveBeenCalledTimes(1);
  });

  it("puts the agent's draft into the editor as unsaved text, and discarding it removes it", async () => {
    const activity = createAgentActivityStore();
    const api = fakeApi();
    render(<MemoryRouter><StrategiesView api={api} pairs={pairs} activity={activity} /></MemoryRouter>);
    await userEvent.click(await screen.findByRole("button", { name: /US100 pullback/ }));
    await screen.findByText(/rewizja 4/);

    const drafted = { ...DOCUMENT, name: "with a tighter stop" };
    vi.mocked(api.draft).mockImplementation(async () => ({ document: drafted, seq: 3, updatedAt: new Date() }));
    activity.turnFinished();

    expect(await screen.findByText(/Agent wpisał zmianę do edytora/)).toBeInTheDocument();
    expect(screen.getByText("niezapisane zmiany")).toBeInTheDocument();
    // Published by an effect after the render that shows the banner, so it is waited for, not read at once.
    await waitFor(() => expect(strategyInView()?.draft).toContain("with a tighter stop"));

    await userEvent.click(screen.getByRole("button", { name: "Porzuć zmiany" }));
    expect(api.discardDraft).toHaveBeenCalledWith(7, expect.anything());
    await waitFor(() => expect(strategyInView()?.draft).toBeNull());
  });
});

describe("StrategiesView labels", () => {
  beforeEach(() => localStorage.removeItem(LIST_VIEW_KEY));

  const other: StrategyItem = { ...item, id: 8, name: "GOLD breakout", symbol: "GOLD" };
  const view = (api: StrategiesApi) =>
    render(<MemoryRouter><StrategiesView api={api} pairs={pairs} activity={createAgentActivityStore()} /></MemoryRouter>);

  it("sets a group for the selected strategies, which move into its section", async () => {
    const api = fakeApi({ strategies: vi.fn(async () => [item, other]), setLabels: vi.fn(async () => []) });
    view(api);
    await userEvent.click(await screen.findByRole("checkbox", { name: "zaznacz US100 pullback" }));
    await userEvent.click(screen.getByRole("checkbox", { name: "zaznacz GOLD breakout" }));

    vi.mocked(api.strategies).mockImplementation(async () => [item, other].map((s) => ({ ...s, group: "Koniec dnia" })));
    await userEvent.type(screen.getByRole("combobox", { name: "Grupa zaznaczonych" }), "Koniec dnia");
    await userEvent.click(within(screen.getByRole("toolbar")).getByRole("button", { name: "Ustaw grupę" }));

    expect(api.setLabels).toHaveBeenCalledWith([7, 8], { group: "Koniec dnia" }, expect.anything());
    const section = await screen.findByRole("region", { name: "Koniec dnia" });
    expect(within(section).getAllByRole("listitem")).toHaveLength(2);
  });

  it("changes only the selected strategies the filters still show", async () => {
    const api = fakeApi({ strategies: vi.fn(async () => [{ ...item, tags: ["x"] }, other]), setLabels: vi.fn(async () => []) });
    view(api);
    await userEvent.click(await screen.findByRole("checkbox", { name: "zaznacz US100 pullback" }));
    await userEvent.click(screen.getByRole("checkbox", { name: "zaznacz GOLD breakout" }));
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Filtr tagu" }), "x");

    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Stan zaznaczonych" }), "rejected");

    expect(api.setLabels).toHaveBeenCalledWith([7], { status: "rejected" }, expect.anything());
  });

  it("shows a refusal with the strategy it names and leaves the list as it was", async () => {
    const reason = "strategy 7 „US100 pullback” would have 13 tags; a strategy has at most 12";
    const api = fakeApi({
      setLabels: vi.fn(async () => {
        throw new Refused("the labels cannot be set; nothing was changed", [{ path: "add_tags", message: reason, column: null, hint: null }]);
      }),
    });
    view(api);
    await userEvent.click(await screen.findByRole("checkbox", { name: "zaznacz US100 pullback" }));
    await userEvent.type(screen.getByRole("textbox", { name: "Tag zaznaczonych" }), "momentum");
    await userEvent.click(screen.getByRole("button", { name: "Dodaj tag" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(reason);
    expect(api.strategies).toHaveBeenCalledTimes(1);
  });

  it("names the filters that leave nothing instead of showing an empty list", async () => {
    view(fakeApi({ strategies: vi.fn(async () => [{ ...item, tags: ["wybicie"] }, other]) }));

    await userEvent.selectOptions(await screen.findByRole("combobox", { name: "Filtr tagu" }), "wybicie");
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Filtr instrumentu" }), "GOLD");

    expect(screen.getByText("Żadna strategia nie pasuje: tag „wybicie”, instrument GOLD.")).toBeInTheDocument();
  });

  it("comes back split by status with the rejected section collapsed, as the operator left it", async () => {
    localStorage.setItem(LIST_VIEW_KEY, JSON.stringify({ by: "status", collapsed: ["status:rejected"], filter: { showRejected: true } }));
    view(fakeApi({ strategies: vi.fn(async (): Promise<StrategyItem[]> => [{ ...item, status: "watch" }, { ...other, status: "rejected" }]) }));

    expect(await screen.findByRole("button", { name: /^odrzucona \d+$/ })).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: /^obserwacja \d+$/ })).toHaveAttribute("aria-expanded", "true");
  });
});
