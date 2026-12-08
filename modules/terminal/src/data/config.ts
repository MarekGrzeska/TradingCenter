/**
 * Where the archive lives, as a relative path or a full URL. HTTP and WebSocket are configured separately
 * because Static Web Apps cannot proxy the socket (design.md), so the two may need different hosts.
 */

const ABSOLUTE_URL = /^https?:\/\//i;
const ABSOLUTE_WS_URL = /^wss?:\/\//i;

/** A relative HTTP path needs no expansion — `fetch("/api/x")` already
 *  resolves against the page origin. Only trims a trailing slash so callers can
 *  join paths with a plain template string. */
export function resolveHttpBase(raw: string): string {
  return raw.replace(/\/+$/, "");
}

/** `new WebSocket("/ws")` throws — a WebSocket URL must be absolute — so a relative base is expanded against
 *  the page's origin, upgrading the scheme so a page served over TLS never opens a plaintext socket. */
export function resolveWsBase(
  raw: string,
  loc: Pick<Location, "protocol" | "host"> = window.location,
): string {
  const trimmed = raw.replace(/\/+$/, "");
  if (ABSOLUTE_WS_URL.test(trimmed)) {
    return trimmed;
  }
  if (ABSOLUTE_URL.test(trimmed)) {
    return trimmed.replace(/^http/i, "ws");
  }
  const scheme = loc.protocol === "https:" ? "wss" : "ws";
  const path = trimmed.startsWith("/") ? trimmed : `/${trimmed}`;
  return `${scheme}://${loc.host}${path}`;
}

export interface Endpoints {
  /** `market-data`, for candles — a range read and the subscription — and,
   *  proxied through it, `capital-gateway`'s instrument catalogue. One
   *  address for both, because the browser cannot reach the gateway on its
   *  own any more. */
  archiveHttp: string;
  archiveWs: string;
  /** The workbench: the conversation, its cost, the catalogues and a run's progress. **One address**, because
   *  they are one process. Its own rather than a path under the archive's, since SWA cannot proxy a stream. */
  workbenchHttp: string;
  /** `polymarket-data`, for the prediction-market archive — the workbench's address plus `/polymarket` since
   *  the archive became a package of that process, and so the workbench's scope. Kept as its own setting,
   *  because the archive is still its own contract. */
  polymarketHttp: string;
  /** `social-data`, for the posts: the archive of what was said and what a model made of it. The
   *  workbench's address plus `/social`, for the reason the prediction-market archive is. */
  socialHttp: string;
  /** `youtube-data`, for the films: what was said in the videos the operator follows, and what a model made of it. The
   *  workbench's address plus `/youtube`, when the workbench has the package — it is the one back end that may be absent. */
  youtubeHttp: string;
  /** `telegram_gateway`, for the door to Telegram: the owner account, the bots, who receives and which purpose goes to
   *  whom. The workbench's address plus `/telegram`, and the workbench's scope — but a route record of its own, where the
   *  operator's terminal is admitted next to `az` and nobody else is. */
  telegramHttp: string;
  /** `alerts`, for the rules that decide who is told what: the workbench's address plus `/alerts`, when the workbench has the
   *  package — like the YouTube archive, it may be absent, and the tab says so rather than showing no rules. */
  alertsHttp: string;
  /** `strategies`, for strategies as documents and their backtests: the workbench's address plus `/strategies`, when the
   *  workbench has the package. Asked with the workbench's scope — it is that process's audience, and no scope of its own
   *  would be anything but the same string under another name. */
  strategiesHttp: string;
  /** `automations`, for skills and artifacts: the workbench's address plus `/automations`, when the package is there. */
  automationsHttp: string;
  /** `capital-gateway`, for the account. It used to have no address here at all; what changed is that the
   *  gateway recognises an authenticated browser. In dev this is a prefix the dev server proxies. */
  gatewayHttp: string;
}

// Same defaults as .env.example, so a checkout without one falls back to the dev proxy. The `-api` suffix
// keeps the prefix clear of the tab routes — a back end answering a tab's prefix shadows that tab.
const DEFAULT_ARCHIVE_HTTP = "/archive-api";
const DEFAULT_ARCHIVE_WS = "/archive-api/ws";
const DEFAULT_WORKBENCH_HTTP = "/workbench-api";
const DEFAULT_GATEWAY_HTTP = "/gateway-api";
const DEFAULT_POLYMARKET_HTTP = "/polymarket-api";
const DEFAULT_SOCIAL_HTTP = "/social-api";
const DEFAULT_YOUTUBE_HTTP = "/youtube-api";
const DEFAULT_TELEGRAM_HTTP = "/telegram-api";
const DEFAULT_ALERTS_HTTP = "/alerts-api";
const DEFAULT_STRATEGIES_HTTP = "/strategies-api";
const DEFAULT_AUTOMATIONS_HTTP = "/automations-api";

export interface EnvVars {
  VITE_ARCHIVE_HTTP?: string;
  VITE_ARCHIVE_WS?: string;
  VITE_WORKBENCH_HTTP?: string;
  VITE_GATEWAY_HTTP?: string;
  VITE_LIVE_GATEWAY_HTTP?: string;
  VITE_POLYMARKET_HTTP?: string;
  VITE_SOCIAL_HTTP?: string;
  VITE_YOUTUBE_HTTP?: string;
  VITE_TELEGRAM_HTTP?: string;
  VITE_ALERTS_HTTP?: string;
  VITE_STRATEGIES_HTTP?: string;
  VITE_AUTOMATIONS_HTTP?: string;
  VITE_ENTRA_CLIENT_ID?: string;
  VITE_ENTRA_TENANT_ID?: string;
  VITE_ENTRA_SCOPE?: string;
  VITE_ENTRA_SCOPE_WORKBENCH?: string;
  VITE_ENTRA_SCOPE_GATEWAY?: string;
  VITE_ENTRA_SCOPE_POLYMARKET?: string;
  VITE_ENTRA_SCOPE_SOCIAL?: string;
  VITE_ENTRA_SCOPE_YOUTUBE?: string;
  VITE_ENTRA_SCOPE_TELEGRAM?: string;
  VITE_ENTRA_SCOPE_ALERTS?: string;
}

/** One scope per module, because each accepts a token minted for its **own** audience. `archive` keeps
 *  `VITE_ENTRA_SCOPE`'s plain name and is the required one; the rest absent means no credential, not this one. */
export interface ModuleScopes {
  archive: string;
  workbench: string | null;
  gateway: string | null;
  polymarket: string | null;
  social: string | null;
  youtube: string | null;
  telegram: string | null;
  alerts: string | null;
}

/** Which Entra registration the terminal signs the operator in against, and what it asks
 *  a token *for* — per module, never one token for all of them. */
export interface EntraConfig {
  clientId: string;
  tenantId: string;
  scopes: ModuleScopes;
}

/**
 * `null` is a working mode: locally the archive has nothing in front of it, and demanding a sign-in would make
 * `pnpm dev` depend on a tenant. All three values or none — two is a typo that fails much later.
 */
export function resolveEntra(env: EnvVars = import.meta.env): EntraConfig | null {
  const clientId = env.VITE_ENTRA_CLIENT_ID?.trim();
  const tenantId = env.VITE_ENTRA_TENANT_ID?.trim();
  const scope = env.VITE_ENTRA_SCOPE?.trim();

  if (!clientId && !tenantId && !scope) return null;
  if (!clientId || !tenantId || !scope) {
    throw new Error(
      "VITE_ENTRA_CLIENT_ID, VITE_ENTRA_TENANT_ID and VITE_ENTRA_SCOPE must be set together " +
        "or left out together — a partial set cannot sign anyone in.",
    );
  }
  // Each per-module scope is optional on its own: a module with no scope is called with no credential, which
  // its gate refuses in a way the tab can name. Reaching for the archive's token would tell five gates one thing.
  return {
    clientId,
    tenantId,
    scopes: {
      archive: scope,
      workbench: env.VITE_ENTRA_SCOPE_WORKBENCH?.trim() || null,
      gateway: env.VITE_ENTRA_SCOPE_GATEWAY?.trim() || null,
      polymarket: env.VITE_ENTRA_SCOPE_POLYMARKET?.trim() || null,
      social: env.VITE_ENTRA_SCOPE_SOCIAL?.trim() || null,
      youtube: env.VITE_ENTRA_SCOPE_YOUTUBE?.trim() || null,
      telegram: env.VITE_ENTRA_SCOPE_TELEGRAM?.trim() || null,
      alerts: env.VITE_ENTRA_SCOPE_ALERTS?.trim() || null,
    },
  };
}

/** The live account's gateway (`live-account-trading`), or null: unset is the usual state, and then the terminal shows
 *  no live account at all. No default and no dev proxy — the live account runs on the server only. Asked with the same
 *  scope as the demo gateway, whose API audience it shares. */
export function resolveLiveGatewayHttp(env: EnvVars = import.meta.env): string | null {
  const raw = env.VITE_LIVE_GATEWAY_HTTP?.trim();
  return raw ? resolveHttpBase(raw) : null;
}

export function resolveEndpoints(
  env: EnvVars = import.meta.env,
  loc: Pick<Location, "protocol" | "host"> = window.location,
): Endpoints {
  return {
    archiveHttp: resolveHttpBase(env.VITE_ARCHIVE_HTTP || DEFAULT_ARCHIVE_HTTP),
    archiveWs: resolveWsBase(env.VITE_ARCHIVE_WS || DEFAULT_ARCHIVE_WS, loc),
    workbenchHttp: resolveHttpBase(env.VITE_WORKBENCH_HTTP || DEFAULT_WORKBENCH_HTTP),
    gatewayHttp: resolveHttpBase(env.VITE_GATEWAY_HTTP || DEFAULT_GATEWAY_HTTP),
    polymarketHttp: resolveHttpBase(env.VITE_POLYMARKET_HTTP || DEFAULT_POLYMARKET_HTTP),
    socialHttp: resolveHttpBase(env.VITE_SOCIAL_HTTP || DEFAULT_SOCIAL_HTTP),
    youtubeHttp: resolveHttpBase(env.VITE_YOUTUBE_HTTP || DEFAULT_YOUTUBE_HTTP),
    telegramHttp: resolveHttpBase(env.VITE_TELEGRAM_HTTP || DEFAULT_TELEGRAM_HTTP),
    alertsHttp: resolveHttpBase(env.VITE_ALERTS_HTTP || DEFAULT_ALERTS_HTTP),
    strategiesHttp: resolveHttpBase(env.VITE_STRATEGIES_HTTP || DEFAULT_STRATEGIES_HTTP),
    automationsHttp: resolveHttpBase(env.VITE_AUTOMATIONS_HTTP || DEFAULT_AUTOMATIONS_HTTP),
  };
}
