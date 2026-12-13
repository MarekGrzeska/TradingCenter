// The account's data and its rhythm. Polled every ten seconds — half as often as the terminal, which spends the same
// 10 req/s per-account budget — and only while this tab is on screen; the app being in the background pauses it too
// (react-query's focus manager follows AppState). Pulling the list down reads at once.
import { useIsFocused } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { useApp } from "../app-context.tsx";
import { createDemoApi, createLiveApi } from "./api.ts";

export const POLL_MS = 10_000;

/** What a poll waits for: a number while the tab is showing, `false` while it is not. */
export const pollWhile = (visible: boolean): number | false => (visible ? POLL_MS : false);

export function useDemoAccounts(selectedId: string | null) {
  const { gateway } = useApp();
  const api = useMemo(() => createDemoApi(gateway), [gateway]);
  const visible = useIsFocused();
  const accounts = useQuery({
    queryKey: ["demo", "accounts"],
    queryFn: ({ signal }) => api.accounts(signal),
    enabled: visible,
    refetchInterval: pollWhile(visible),
  });
  const chosen = selectedId ?? accounts.data?.find((a) => a.active)?.id ?? null;
  const positions = useQuery({
    queryKey: ["demo", "positions", chosen],
    queryFn: ({ signal }) => api.positions(signal, chosen),
    enabled: visible && accounts.data !== undefined,
    refetchInterval: pollWhile(visible),
  });
  return { api, accounts, positions, chosen };
}

/** `viewingId` null follows the traded account; another one is only ever read. */
export function useLiveAccounts(viewingId: string | null) {
  const { liveGateway } = useApp();
  const api = useMemo(() => (liveGateway === null ? null : createLiveApi(liveGateway)), [liveGateway]);
  const visible = useIsFocused();
  const on = visible && api !== null;
  const viewing = viewingId ?? "traded";
  const accounts = useQuery({ queryKey: ["live", "accounts"], queryFn: ({ signal }) => api!.accounts(signal), enabled: on, refetchInterval: pollWhile(on) });
  const positions = useQuery({ queryKey: ["live", "positions", viewing], queryFn: ({ signal }) => api!.positions(signal, viewingId), enabled: on, refetchInterval: pollWhile(on) });
  const orders = useQuery({ queryKey: ["live", "orders", viewing], queryFn: ({ signal }) => api!.workingOrders(signal, viewingId), enabled: on, refetchInterval: pollWhile(on) });
  return { api, accounts, positions, orders };
}
