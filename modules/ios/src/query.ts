// Data and its cache: react-query kept on disk for 7 days, so the last data shows without network, and a write without
// network is refused with a clear message instead of being lost silently. Fetching pauses with the app (`focusManager`).
import AsyncStorage from "@react-native-async-storage/async-storage";
import { createAsyncStoragePersister } from "@tanstack/query-async-storage-persister";
import { focusManager, QueryClient, type UseQueryResult } from "@tanstack/react-query";
import type { AppStateStatus } from "react-native";
import { ApiError, classify } from "./api/http.ts";
import { SignInRequired } from "./auth/session.ts";
import { t } from "./strings.ts";

export const CACHE_MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 15_000,
        gcTime: CACHE_MAX_AGE_MS,
        // A refusal (4xx) or a missing sign-in does not get better by asking again.
        retry: (count, error) => !(error instanceof SignInRequired) && !(error instanceof ApiError && error.status < 500) && count < 2,
      },
      mutations: { retry: false },
    },
  });
}

export const persister = createAsyncStoragePersister({ storage: AsyncStorage, key: "tradingcenter.cache" });

/** Tells react-query whether the app is in front: in the background nothing is fetched or refetched. */
export function trackAppState(status: AppStateStatus): void {
  focusManager.setFocused(status === "active");
}

export const isNetworkError = (error: unknown): boolean => classify(error) === "unreachable";

/** The message for a failed write. */
export function writeErrorText(error: unknown): string {
  if (isNetworkError(error)) return t.offline.write;
  if (error instanceof ApiError) return error.message;
  return t.source.unknown;
}

/** When the screen shows cached data because fetching failed for the network: the time of that data. */
export function cachedAt(query: Pick<UseQueryResult<unknown>, "data" | "isError" | "error" | "dataUpdatedAt">): number | null {
  return query.isError && query.data !== undefined && isNetworkError(query.error) ? query.dataUpdatedAt : null;
}
