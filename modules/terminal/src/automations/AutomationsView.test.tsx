import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { AutomationsView } from "./AutomationsView";
import {
  Refused,
  describeSchedule,
  reasonsFor,
  runDuration,
  type Automation,
  type AutomationsApi,
  type Question,
  type RunLine,
} from "./automationsApi";
import { QuestionsPanel } from "./QuestionsPanel";

/** The tab from the operator's seat: a failed run and a silent runner, a package that is not there, a refused save, and
 *  "run now" with an input. */

function runLine(overrides: Partial<RunLine> = {}): RunLine {
  return {
    id: 12,
    automation: "psv-us100",
    status: "failed",
    source: "schedule",
    reason: "timeout: still running after 20 minutes",
    summary: null,
    skill_name: "psv-us100",
    skill_revision: 3,
    queued_at: "2026-12-09T05:30:00Z",
    started_at: "2026-12-09T05:31:00Z",
    finished_at: "2026-12-09T05:51:00Z",
    ...overrides,
  };
}

function automation(overrides: Partial<Automation> = {}): Automation {
  return {
    name: "psv-us100",
    skill: "psv-us100",
    description: "Analiza PSV",
    inputs: [{ name: "url", type: "string", description: "the article", required: true, default: null }],
    tools: ["WebFetch"],
    timeout_minutes: 20,
    max_delay_minutes: 120,
    max_turns: 80,
    open_questions: 0,
    schedule: { times: ["06:30"], days: [1, 2, 3, 4, 5] },
    enabled: true,
    updated_at: "2026-12-08T12:00:00Z",
    last_run: runLine(),
    ...overrides,
  };
}

function question(overrides: Partial<Question> = {}): Question {
  return {
    id: 7,
    automation: "lab-koncepcje",
    run_id: 31,
    text: "Which instrument first?",
    options: ["US100", "OIL_CRUDE"],
    default_answer: "US100",
    state: "open",
    answer_option: null,
    answer_text: null,
    answered_at: null,
    answered_via: null,
    received_by_run: null,
    created_at: "2026-12-15T00:50:00Z",
    expires_at: "2026-12-22T00:50:00Z",
    ...overrides,
  };
}

function api(overrides: Partial<AutomationsApi> = {}): AutomationsApi {
  return {
    state: vi.fn(async () => ({
      runner_connected: false,
      last_claim_at: "2026-12-09T05:20:00Z",
      queued: 0,
      running: 0,
      today: 1,
      max_runs_per_day: 20,
      alerts_connected: false,
      candles_connected: false,
    })),
    catalog: vi.fn(async () => ({
      skills: ["psv-us100"],
      tools: [
        { name: "WebFetch", surface: "claude-code", description: "read a page" },
        { name: "mcp__tc-market__get_candles", surface: "tc-market", description: "candles" },
      ],
      styles: [],
    })),
    automations: vi.fn(async () => [automation()]),
    save: vi.fn(async () => undefined),
    remove: vi.fn(async () => undefined),
    run: vi.fn(async () => 13),
    runs: vi.fn(async () => [runLine({ id: 13, status: "queued", source: "operator", reason: null, started_at: null, finished_at: null })]),
    readRun: vi.fn(),
    cancel: vi.fn(async () => undefined),
    skills: vi.fn(async () => []),
    revisions: vi.fn(async () => []),
    revision: vi.fn(),
    saveSkill: vi.fn(async () => 2),
    questions: vi.fn(async () => [question()]),
    answer: vi.fn(async () => question({ state: "answered", answer_option: 1 })),
    skip: vi.fn(async () => question({ state: "skipped" })),
    hints: vi.fn(async () => []),
    saveHint: vi.fn(),
    deleteHint: vi.fn(async () => undefined),
    ...overrides,
  };
}

function open(client: AutomationsApi) {
  return render(
    <MemoryRouter initialEntries={["/automations"]}>
      <AutomationsView api={client} />
    </MemoryRouter>,
  );
}

describe("AutomationsView", () => {
  it("shows a run that failed on its timeout in the automation's row, and warns that the runner is not asking", async () => {
    open(api());

    const row = (await screen.findByText("skill psv-us100")).closest("tr")!;
    expect(within(row).getByText(/failed — timeout: still running after 20 minutes/)).toBeTruthy();
    expect((await screen.findByRole("alert")).textContent).toMatch(/runner on the agent is not asking for work/);
  });

  it("says the package is not there instead of an empty list", async () => {
    open(api({ state: vi.fn(async () => null) }));

    expect(await screen.findByText(/no automations package/)).toBeTruthy();
  });

  it("puts the package's refusal of a tool beside the list of tools", async () => {
    const client = api({
      save: vi.fn(async () => {
        throw new Refused("the automation psv-us100 was not saved", [
          "tools: mcp__tc-trading__place_order is not one a run may be given",
        ]);
      }),
    });
    open(client);
    await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
    await userEvent.click(await screen.findByRole("button", { name: "Save" }));

    expect(await screen.findByText("mcp__tc-trading__place_order is not one a run may be given")).toBeTruthy();
    expect(client.save).toHaveBeenCalledWith("psv-us100", expect.objectContaining({ tools: ["WebFetch"] }), expect.anything());
  });

  it("runs an automation now with the article's address and shows the queued run by the operator", async () => {
    const client = api();
    open(client);
    await userEvent.click(await screen.findByRole("button", { name: "Run now" }));
    await userEvent.type(screen.getByLabelText(/^url/), "https://comparic.pl/strategia-psv");
    await userEvent.click(screen.getByRole("button", { name: "Run" }));

    expect(client.run).toHaveBeenCalledWith("psv-us100", { url: "https://comparic.pl/strategia-psv" }, expect.anything());
    const runs = await screen.findByRole("table", { name: "Runs" });
    expect(within(runs).getByText("operator")).toBeTruthy();
    expect(within(runs).getByText("queued")).toBeTruthy();
  });
});

describe("questions a run left", () => {
  it("counts the open ones in the automation's row and sends the chosen option with the operator's words", async () => {
    const client = api({ automations: vi.fn(async () => [automation({ open_questions: 1 })]) });
    open(client);
    expect(await screen.findByText("1 open question")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Questions" }));
    await userEvent.click(await screen.findByLabelText("OIL_CRUDE"));
    await userEvent.type(screen.getByLabelText("Your answer"), "only the EIA week");
    await userEvent.click(screen.getByRole("button", { name: "Answer" }));

    expect(client.answer).toHaveBeenCalledWith(7, { option: 1, text: "only the EIA week" }, expect.anything());
  });

  it("shows why the package refused an answer to a question that expired meanwhile", async () => {
    const client = api({
      answer: vi.fn(async () => {
        throw new Refused("the question 7 was not answered", [
          "expired: the question is older than 7 days; the run takes its default answer",
        ]);
      }),
    });
    render(<QuestionsPanel api={client} of={{ runId: 31 }} />);
    await userEvent.click(await screen.findByLabelText("US100"));
    await userEvent.click(screen.getByRole("button", { name: "Answer" }));

    expect((await screen.findByRole("alert")).textContent).toMatch(/^expired: .* default answer$/);
  });

  it("offers nothing to do on an answer a run already received", async () => {
    const client = api({
      questions: vi.fn(async () => [question({ state: "answered", answer_option: 0, received_by_run: 32 })]),
    });
    render(<QuestionsPanel api={client} of={{ runId: 31 }} />);

    expect(await screen.findByText("received by run #32")).toBeTruthy();
    expect(screen.getByText("answer: US100")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Answer" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Skip" })).toBeNull();
  });
});

describe("what the tab derives", () => {
  it("files a reason under its field, writes a schedule in words and a run's length", () => {
    expect(reasonsFor(["tools: x is not allowed", "input.url: required", "skill: none"], "tools")).toEqual(["x is not allowed"]);
    expect(reasonsFor(["input.url: required"], "input.url")).toEqual(["required"]);
    expect(describeSchedule({ times: ["06:30"], days: [1, 2, 3, 4, 5] })).toBe("06:30 Mon–Fri");
    expect(describeSchedule(null)).toBe("by hand");
    expect(runDuration(runLine(), new Date())).toBe("20m 0s");
  });
});
