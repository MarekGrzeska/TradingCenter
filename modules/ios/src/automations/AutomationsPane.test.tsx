import { fireEvent, screen, waitFor } from "@testing-library/react-native";
import { ApiError } from "../api/http.ts";
import { SignalsScreen } from "../signals/SignalsScreen.tsx";
import { fakeHttp, renderScreen } from "../../test/render.tsx";
import { prepareInput, questionsBadge, scheduleText } from "./form.ts";

const FAILED = { id: 3, automation: "psv-us100", status: "failed" as const, source: "schedule" as const, reason: "the run exceeded its time limit", summary: null, skill_name: "psv-us100", skill_revision: 2, queued_at: "2026-12-08T06:30:00Z", started_at: "2026-12-08T06:31:00Z", finished_at: "2026-12-08T06:51:00Z" };
const AUTOMATION = {
  name: "psv-us100", skill: "psv-us100", description: "Analiza PSV z artykułu", tools: ["WebFetch"], timeout_minutes: 20, max_delay_minutes: 120, max_turns: 80, open_questions: 1, enabled: true, updated_at: "2026-12-01T00:00:00Z",
  inputs: [{ name: "url", type: "string" as const, description: "adres artykułu", required: true, default: null }],
  schedule: { times: ["07:30"], days: [1, 2, 3, 4, 5] },
  last_run: FAILED,
};
const QUESTIONS = "/automations/questions?automation=psv-us100";
const QUESTION = {
  id: 7, automation: "psv-us100", run_id: 3, text: "Który poziom rysować pierwszy?", options: ["wsparcie", "opór"], default_answer: "wsparcie",
  state: "open" as const, answer_option: null, answer_text: null, answered_at: null, answered_via: null, received_by_run: null,
  created_at: "2026-12-08T06:50:00Z", expires_at: "2026-12-15T06:50:00Z",
};
const base = {
  "/polymarket/events": [], "/polymarket/groups": [], "/automations/automations": { automations: [AUTOMATION] },
  [QUESTIONS]: { questions: [QUESTION], next_before: null }, "/automations/hints?automation=psv-us100": { hints: [] },
};
const RUNS = "/automations/runs?automation=psv-us100&limit=20";
const ARTIFACTS = "/automations/artifacts?automation=psv-us100&limit=100";

async function openAutomation(http: ReturnType<typeof fakeHttp>, confirmed = true) {
  const authenticate = jest.fn(async () => confirmed);
  await renderScreen(<SignalsScreen authenticate={authenticate} />, { workbench: http });
  await fireEvent.press(await screen.findByRole("tab", { name: "Automatyzacje" }));
  await fireEvent.press(await screen.findByRole("button", { name: "psv-us100" }));
  return authenticate;
}

describe("Automatyzacje", () => {
  it("shows a failed last run with its reason, and the runs with the artifacts they saved", async () => {
    const http = fakeHttp({ ...base, [RUNS]: { runs: [FAILED], next_before: null }, [ARTIFACTS]: { artifacts: [], next_before: null } });
    await renderScreen(<SignalsScreen />, { workbench: http });
    await fireEvent.press(await screen.findByRole("tab", { name: "Automatyzacje" }));

    expect(await screen.findByText(/ostatni bieg: nieudany, .* — the run exceeded its time limit/)).toBeTruthy();
  });

  it("opens a run's artifact over the details", async () => {
    const saved = { id: 5, title: "PSV US100 — 8 grudnia", kind: "markdown" as const, collection: "psv-us100", summary: "Poziomy na dziś", source_url: null, symbol: null, chart_drawings: null, author: "run" as const, run_id: 3, automation: "psv-us100", size_bytes: 10, created_at: "2026-12-08T06:50:00Z" };
    const http = fakeHttp({ ...base, [RUNS]: { runs: [FAILED], next_before: null }, [ARTIFACTS]: { artifacts: [saved], next_before: null }, "/automations/artifacts/5": { artifact: saved, body: "# PSV" } });
    await openAutomation(http);

    await fireEvent.press(await screen.findByRole("button", { name: saved.title }));

    expect(await screen.findByText("Poziomy na dziś")).toBeTruthy();
  });

  it("says the package is not mounted instead of an empty list", async () => {
    await renderScreen(<SignalsScreen />, { workbench: fakeHttp({ ...base, "/automations/automations": new ApiError(404, "Not Found") }) });
    await fireEvent.press(await screen.findByRole("tab", { name: "Automatyzacje" }));

    expect(await screen.findByText(/Pakiet automatyzacji nie jest zamontowany/)).toBeTruthy();
  });

  it("runs with the typed input after Face ID, and blocks a required field left empty", async () => {
    const sent: unknown[] = [];
    const http = fakeHttp({ ...base, [RUNS]: { runs: [], next_before: null }, [ARTIFACTS]: { artifacts: [], next_before: null }, "POST /automations/automations/psv-us100/runs": (init?: unknown) => { sent.push((init as { body: unknown }).body); return { id: 9, status: "queued", created: true }; } });
    const authenticate = await openAutomation(http);

    await fireEvent.press(await screen.findByRole("button", { name: "Uruchom" }));
    expect(await screen.findByText("pole wymagane")).toBeTruthy();
    expect(authenticate).not.toHaveBeenCalled();

    await fireEvent.changeText(screen.getByLabelText("url"), "https://comparic.pl/strategia-psv");
    await fireEvent.press(screen.getByRole("button", { name: "Uruchom" }));
    expect(await screen.findByText("Bieg czeka w kolejce.")).toBeTruthy();
    expect(sent).toEqual([{ input: { url: "https://comparic.pl/strategia-psv" } }]);
  });

  it("sends nothing when Face ID does not confirm, and shows the package's reason for a refusal", async () => {
    const http = fakeHttp({ ...base, [RUNS]: { runs: [{ ...FAILED, id: 4, status: "queued", reason: null, finished_at: null, started_at: null }], next_before: null }, [ARTIFACTS]: { artifacts: [], next_before: null }, "POST /automations/automations/psv-us100/runs": new ApiError(422, "the automation psv-us100 was not run: the daily ceiling of 20 runs is reached") });
    const authenticate = await openAutomation(http, false);
    await fireEvent.press(await screen.findByRole("button", { name: "Anuluj bieg" }));
    expect(await screen.findByText(/Nie potwierdzono tożsamości/)).toBeTruthy();
    expect(http.calls.some((c) => c.method === "POST")).toBe(false);

    authenticate.mockResolvedValue(true);
    await fireEvent.changeText(screen.getByLabelText("url"), "https://x");
    await fireEvent.press(screen.getByRole("button", { name: "Uruchom" }));
    expect(await screen.findByText(/Odmowa: .*daily ceiling/)).toBeTruthy();
  });
});

describe("questions a run left", () => {
  const empty = { [RUNS]: { runs: [], next_before: null }, [ARTIFACTS]: { artifacts: [], next_before: null } };

  it("counts them on the list and answers with an option, without Face ID", async () => {
    const sent: unknown[] = [];
    const http = fakeHttp({ ...base, ...empty, "POST /automations/questions/7/answer": (init?: unknown) => { sent.push((init as { body: unknown }).body); return { ...QUESTION, state: "answered", answer_option: 1 }; } });
    await renderScreen(<SignalsScreen />, { workbench: http });
    await fireEvent.press(await screen.findByRole("tab", { name: "Automatyzacje" }));
    expect(await screen.findByText("1 pytanie")).toBeTruthy();
    const authenticate = await openAutomation(http);

    await fireEvent.press(await screen.findByRole("radio", { name: "opór" }));
    await fireEvent.press(screen.getByRole("button", { name: "Odpowiedz" }));

    await waitFor(() => expect(sent).toEqual([{ option: 1, text: null }]));
    expect(authenticate).not.toHaveBeenCalled();
  });

  it("keeps the typed answer when the request fails", async () => {
    const http = fakeHttp({ ...base, ...empty, "POST /automations/questions/7/answer": new ApiError(409, "the question 7 was not answered: expired: the question is older than 7 days; the run takes its default answer") });
    await openAutomation(http);

    await fireEvent.changeText(await screen.findByLabelText("Twoja odpowiedź"), "tylko opór z piątku");
    await fireEvent.press(screen.getByRole("button", { name: "Odpowiedz" }));

    expect(await screen.findByText(/Odmowa: .*expired/)).toBeTruthy();
    expect(screen.getByLabelText("Twoja odpowiedź").props.value).toBe("tylko opór z piątku");
  });

  it("offers nothing to do on an answer a run already received", async () => {
    const received = { ...QUESTION, state: "answered" as const, answer_option: 0, answered_at: "2026-12-08T08:00:00Z", received_by_run: 4 };
    await openAutomation(fakeHttp({ ...base, ...empty, [QUESTIONS]: { questions: [received], next_before: null } }));

    expect(await screen.findByText("odebrał bieg #4")).toBeTruthy();
    expect(screen.getByText("odpowiedź: wsparcie")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Odpowiedz" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Pomiń" })).toBeNull();
  });
});

describe("the run form", () => {
  it("turns text into the field's type and leaves an empty optional field to its default", () => {
    const fields = [
      { name: "n", type: "integer" as const, description: "", required: false, default: 3 },
      { name: "x", type: "number" as const, description: "", required: true, default: null },
      { name: "flag", type: "boolean" as const, description: "", required: false, default: null },
      { name: "note", type: "string" as const, description: "", required: false, default: null },
    ];
    expect(prepareInput(fields, { n: "", x: "1,5", flag: "true", note: "" })).toEqual({ ok: true, input: { x: 1.5, flag: true } });
    expect(prepareInput(fields, { n: "2.5", x: "" })).toEqual({ ok: false, problems: { n: "to musi być liczba całkowita", x: "pole wymagane" } });
    expect(scheduleText({ times: ["07:30"], days: [1, 2, 3, 4, 5] })).toBe("07:30 · pn–pt");
    expect([0, 1, 3, 5, 12, 22].map(questionsBadge)).toEqual([null, "1 pytanie", "3 pytania", "5 pytań", "12 pytań", "22 pytania"]);
  });
});
