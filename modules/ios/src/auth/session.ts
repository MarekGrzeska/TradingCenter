// The operator's tokens on the phone: one refresh token and, for each API, the access token last got for it (design D4).
// `getToken(audience)` hands out the cached one while it has more than five minutes left, otherwise exchanges the
// refresh token for a new one — callers asking for the same audience at the same moment share the exchange. Microsoft
// refusing the refresh signs the operator out; the network being away does not, so the app keeps its cache.
import type { Audience } from "../config.ts";

export interface AccessToken {
  accessToken: string;
  /** When it expires, ms since the epoch. */
  expiresAt: number;
}

export interface Tokens {
  refreshToken: string;
  /** The signed-in account's name, from the ID token, for the "no access" screen. */
  name: string | null;
  access: Partial<Record<Audience, AccessToken>>;
}

export interface TokenStore {
  read(): Promise<Tokens | null>;
  write(tokens: Tokens): Promise<void>;
  clear(): Promise<void>;
}

/** Microsoft refused the refresh token: only signing in again helps. */
export class RefreshRejected extends Error {}

/** There are no usable tokens: the app shows the sign-in screen. */
export class SignInRequired extends Error {
  constructor() {
    super("sign-in required");
  }
}

/** What an exchange returns. `refreshToken` is empty where Microsoft did not rotate it. */
export interface Exchanged {
  accessToken: string;
  refreshToken: string;
  expiresAt: number;
  name: string | null;
}

export type Refresher = (refreshToken: string, audience: Audience) => Promise<Exchanged>;

export interface Session {
  getToken(audience: Audience, options?: { force?: boolean }): Promise<string>;
}

export const REFRESH_MARGIN_MS = 5 * 60 * 1000;

export function createSession(options: { store: TokenStore; refresh: Refresher; now?: () => number; marginMs?: number }): Session {
  const now = options.now ?? Date.now;
  const margin = options.marginMs ?? REFRESH_MARGIN_MS;
  const inflight = new Map<Audience, Promise<string>>();

  const exchange = async (audience: Audience): Promise<string> => {
    // Read again inside: a sibling audience's exchange may have rotated the refresh token while this one waited.
    const current = await options.store.read();
    if (current === null) throw new SignInRequired();
    try {
      const fresh = await options.refresh(current.refreshToken, audience);
      await options.store.write({
        refreshToken: fresh.refreshToken === "" ? current.refreshToken : fresh.refreshToken,
        name: fresh.name ?? current.name,
        access: { ...current.access, [audience]: { accessToken: fresh.accessToken, expiresAt: fresh.expiresAt } },
      });
      return fresh.accessToken;
    } catch (error) {
      if (error instanceof RefreshRejected) {
        await options.store.clear();
        throw new SignInRequired();
      }
      throw error;
    }
  };

  return {
    async getToken(audience, { force = false } = {}) {
      const tokens = await options.store.read();
      if (tokens === null) throw new SignInRequired();
      const cached = tokens.access[audience];
      if (!force && cached !== undefined && cached.expiresAt - now() > margin) return cached.accessToken;
      let pending = inflight.get(audience);
      if (pending === undefined) {
        pending = exchange(audience).finally(() => inflight.delete(audience));
        inflight.set(audience, pending);
      }
      return pending;
    },
  };
}
