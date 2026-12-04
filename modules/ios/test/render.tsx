// Renders a screen with fake HTTP clients, a fresh query cache and fixed time, as the screens get them in the app.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { configure, render } from "@testing-library/react-native";
import type { ReactElement } from "react";
import type { Http } from "../src/api/http.ts";
import { AppProvider, type AppServices } from "../src/app-context.tsx";

// A cold runner takes longer than the library's one second to chain a read after a read.
configure({ asyncUtilTimeout: 5000 });

type Handler = unknown | ((init?: { method?: string; body?: unknown; headers?: Record<string, string> }) => unknown);

/** An HTTP client answering from a table of `"METHOD path"` (GET by default); an Error value is thrown. Calls are recorded. */
export function fakeHttp(routes: Record<string, Handler>, base = "https://fake"): Http & { calls: { method: string; path: string }[] } {
  const calls: { method: string; path: string }[] = [];
  const answer = async (path: string, init?: { method?: string; body?: unknown; headers?: Record<string, string> }) => {
    const method = init?.method ?? "GET";
    calls.push({ method, path });
    const key = `${method} ${path}`;
    const found = key in routes ? routes[key] : method === "GET" && path in routes ? routes[path] : undefined;
    if (found === undefined) throw new Error(`no fake answer for ${key}`);
    const value = typeof found === "function" ? (found as (i?: unknown) => unknown)(init) : found;
    if (value instanceof Error) throw value;
    return value;
  };
  return { base, calls, json: answer as Http["json"], raw: (async () => new Response("")) as Http["raw"] };
}

export function services(overrides: Partial<AppServices> = {}): AppServices {
  return {
    config: {
      tenantId: "t",
      clientId: "c",
      scopes: { workbench: "w", gateway: "g" },
      workbenchUrl: "https://wb.example",
      gatewayUrl: "https://gw.example",
      liveGatewayUrl: null,
    },
    workbench: fakeHttp({}),
    gateway: fakeHttp({}),
    liveGateway: null,
    me: { roles: ["admin"], person: "p" },
    userName: "Marek",
    appVersion: "0.1.0",
    signOut: jest.fn(),
    now: () => new Date("2026-12-04T10:00:00Z"),
    ...overrides,
  };
}

export async function renderScreen(ui: ReactElement, overrides: Partial<AppServices> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
  const value = services(overrides);
  return {
    client,
    value,
    ...(await render(
      <QueryClientProvider client={client}>
        <AppProvider value={value}>{ui}</AppProvider>
      </QueryClientProvider>,
    )),
  };
}
