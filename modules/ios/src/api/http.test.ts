import { SignInRequired } from "../auth/session.ts";
import { ApiError, classify, createHttp } from "./http.ts";

const reply = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status });

function client(responses: Response[], getToken = jest.fn(async (_a: string, o?: { force?: boolean }) => (o?.force ? "fresh" : "old"))) {
  const fetcher = jest.fn(async () => responses.shift() ?? reply(500));
  return { http: createHttp({ base: "https://api.example", audience: "workbench", getToken, fetcher: fetcher as unknown as typeof fetch }), fetcher, getToken };
}

describe("http", () => {
  it("sends the token of its audience and parses the answer", async () => {
    const { http, fetcher } = client([reply(200, { a: 1 })]);

    expect(await http.json("/x")).toEqual({ a: 1 });
    expect(fetcher).toHaveBeenCalledWith("https://api.example/x", expect.objectContaining({ headers: { authorization: "Bearer old" } }));
  });

  it("retries once with a fresh token on 401, and is a sign-in problem when that fails too", async () => {
    const ok = client([reply(401), reply(200, { ok: true })]);
    expect(await ok.http.json("/x")).toEqual({ ok: true });
    expect(ok.getToken).toHaveBeenLastCalledWith("workbench", { force: true });

    const dead = client([reply(401), reply(401)]);
    await expect(dead.http.json("/x")).rejects.toBeInstanceOf(SignInRequired);
  });

  it("reads the detail of a refusal in both shapes the back ends use", async () => {
    await expect(client([reply(422, { detail: "nope" })]).http.json("/x")).rejects.toMatchObject({ status: 422, message: "nope" });
    await expect(client([reply(404, { detail: { detail: "no rule 3", defects: [] } })]).http.json("/x")).rejects.toMatchObject({ message: "no rule 3" });
    const defects = [{ field: "source.poll_interval_seconds", message: "too often" }];
    await expect(client([reply(422, { detail: { detail: "the rule cannot work", defects } })]).http.json("/x")).rejects.toMatchObject({ defects });
  });

  it("tells the caller on 403", async () => {
    const onForbidden = jest.fn();
    const fetcher = jest.fn(async () => reply(403, { detail: "no" }));
    const http = createHttp({ base: "b", audience: "gateway", getToken: async () => "t", onForbidden, fetcher: fetcher as unknown as typeof fetch });

    await expect(http.json("/x")).rejects.toBeInstanceOf(ApiError);
    expect(onForbidden).toHaveBeenCalled();
  });
});

describe("classify", () => {
  it("separates a source out of reach from a session that is over and a server that refused", () => {
    expect(classify(new SignInRequired())).toBe("session");
    expect(classify(new TypeError("Network request failed"))).toBe("unreachable");
    expect(classify(new ApiError(503, "x"))).toBe("unreachable");
    expect(classify(new ApiError(422, "x"))).toBe("refused");
    expect(classify(new Error("boom"))).toBe("unknown");
  });
});
