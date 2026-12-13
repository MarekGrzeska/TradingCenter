import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import { http, HttpResponse, setupServer } from "../test/httpDouble";
import { createStrategiesApi, Refused, SaveConflict } from "./strategiesApi";

/**
 * The wire↔domain seam. What fails quietly here is a save that collided being read as a plain failure — so the editor
 * would not offer the newer revision — and a refusal's problems flattened to a sentence with no place to mark.
 */

const BASE = "http://strategies.test";
const server = setupServer();

beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

const signal = () => new AbortController().signal;

describe("createStrategiesApi", () => {
  it("reads a save that came too late as a conflict naming the latest revision", async () => {
    server.use(
      http.post(`${BASE}/strategies/7/revisions`, () =>
        HttpResponse.json({ detail: "revision 5 was saved after the one this change was made to", latest_revision: 5 }, { status: 409 }),
      ),
    );

    const saving = createStrategiesApi(BASE).save(7, {}, 4, signal());

    await expect(saving).rejects.toBeInstanceOf(SaveConflict);
    await expect(saving).rejects.toMatchObject({ latest: 5 });
  });

  it("keeps every problem of a refused document with its place", async () => {
    const problems = [{ path: "entries[0].when", message: "unknown function", column: 9, hint: "ema" }];
    server.use(
      http.post(`${BASE}/strategies`, () =>
        HttpResponse.json({ detail: "the document is not a valid strategy", problems }, { status: 422 }),
      ),
    );

    const creating = createStrategiesApi(BASE).create({}, signal());

    await expect(creating).rejects.toBeInstanceOf(Refused);
    await expect(creating).rejects.toMatchObject({ problems });
  });

  it("asks for the runs to compare in their order and reads a refusal as the differences it names", async () => {
    const problems = [{ path: "run_id", message: "run 12 covers 2026-01-01 to 2026-02-01, run 11 2026-01-01 to 2026-03-01", column: null, hint: null }];
    let asked = "";
    server.use(
      http.get(`${BASE}/runs/compare`, ({ request }) => {
        asked = new URL(request.url).search;
        return HttpResponse.json({ detail: "these runs cannot be compared", problems }, { status: 422 });
      }),
    );

    const comparing = createStrategiesApi(BASE).compare([12, 11], signal());

    await expect(comparing).rejects.toMatchObject({ problems });
    expect(asked).toBe("?run_id=12&run_id=11");
  });

  it("sends a label change as additions and removals and reads a missing strategy as a refusal naming it", async () => {
    const problems = [{ path: "strategy_ids", message: "strategy 999 does not exist", column: null, hint: null }];
    let sent: unknown = null;
    server.use(
      http.post(`${BASE}/strategies/labels`, async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json({ detail: "the labels cannot be set; nothing was changed", problems }, { status: 404 });
      }),
    );

    const labelling = createStrategiesApi(BASE).setLabels([7, 999], { group: "", addTags: ["momentum"] }, signal());

    await expect(labelling).rejects.toBeInstanceOf(Refused);
    await expect(labelling).rejects.toMatchObject({ problems });
    expect(sent).toEqual({ strategy_ids: [7, 999], group: "", add_tags: ["momentum"], remove_tags: [] });
  });
});
