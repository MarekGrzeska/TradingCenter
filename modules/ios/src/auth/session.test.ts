import { createSession, RefreshRejected, SignInRequired, type Exchanged, type Tokens, type TokenStore } from "./session.ts";

function memoryStore(initial: Tokens | null): TokenStore & { value: Tokens | null } {
  const store = {
    value: initial,
    read: async () => store.value,
    write: async (tokens: Tokens) => {
      store.value = tokens;
    },
    clear: async () => {
      store.value = null;
    },
  };
  return store;
}

const NOW = 1_000_000;
const exchanged = (accessToken: string, overrides: Partial<Exchanged> = {}): Exchanged => ({ accessToken, refreshToken: "", expiresAt: NOW + 3_600_000, name: null, ...overrides });

describe("session", () => {
  it("hands out the cached token of an audience while it has more than five minutes left", async () => {
    const store = memoryStore({ refreshToken: "r", name: null, access: { workbench: { accessToken: "w1", expiresAt: NOW + 10 * 60_000 } } });
    const refresh = jest.fn();

    expect(await createSession({ store, refresh, now: () => NOW }).getToken("workbench")).toBe("w1");
    expect(refresh).not.toHaveBeenCalled();
  });

  it("keeps a token for each audience and asks only for the one that is missing", async () => {
    const store = memoryStore({ refreshToken: "r", name: "Marek", access: { workbench: { accessToken: "w1", expiresAt: NOW + 3_600_000 } } });
    const refresh = jest.fn(async () => exchanged("g1"));
    const session = createSession({ store, refresh, now: () => NOW });

    expect(await session.getToken("gateway")).toBe("g1");
    expect(await session.getToken("workbench")).toBe("w1");
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(refresh).toHaveBeenCalledWith("r", "gateway");
    expect(store.value?.access.workbench?.accessToken).toBe("w1");
    expect(store.value?.name).toBe("Marek");
  });

  it("shares one exchange between callers of the same audience and keeps the old refresh token when none rotates", async () => {
    const store = memoryStore({ refreshToken: "old", name: null, access: {} });
    const refresh = jest.fn(async () => exchanged("w2"));
    const session = createSession({ store, refresh, now: () => NOW });

    expect(await Promise.all([session.getToken("workbench"), session.getToken("workbench")])).toEqual(["w2", "w2"]);
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(store.value?.refreshToken).toBe("old");
  });

  it("stores a rotated refresh token", async () => {
    const store = memoryStore({ refreshToken: "old", name: null, access: {} });
    await createSession({ store, refresh: async () => exchanged("w", { refreshToken: "new" }), now: () => NOW }).getToken("workbench");

    expect(store.value?.refreshToken).toBe("new");
  });

  it("forces a new exchange for a token the server refused", async () => {
    const store = memoryStore({ refreshToken: "r", name: null, access: { workbench: { accessToken: "stale", expiresAt: NOW + 3_600_000 } } });
    const session = createSession({ store, refresh: async () => exchanged("fresh"), now: () => NOW });

    expect(await session.getToken("workbench", { force: true })).toBe("fresh");
  });

  it("signs out when Microsoft refuses the refresh, and does not when only the network is away", async () => {
    const refused = memoryStore({ refreshToken: "r", name: null, access: {} });
    await expect(createSession({ store: refused, refresh: async () => { throw new RefreshRejected("invalid_grant"); }, now: () => NOW }).getToken("workbench")).rejects.toBeInstanceOf(SignInRequired);
    expect(refused.value).toBeNull();

    const offline = memoryStore({ refreshToken: "r", name: null, access: {} });
    await expect(createSession({ store: offline, refresh: async () => { throw new TypeError("Network request failed"); }, now: () => NOW }).getToken("workbench")).rejects.toBeInstanceOf(TypeError);
    expect(offline.value).not.toBeNull();
  });

  it("asks to sign in when nothing is stored", async () => {
    await expect(createSession({ store: memoryStore(null), refresh: jest.fn() }).getToken("gateway")).rejects.toBeInstanceOf(SignInRequired);
  });
});
