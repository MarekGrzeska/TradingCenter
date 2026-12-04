// The app's frame: sign-in state first, then the HTTP clients, the roles and the cached data, then the tabs.
import { PersistQueryClientProvider } from "@tanstack/react-query-persist-client";
import { useQuery } from "@tanstack/react-query";
import Constants from "expo-constants";
import { fetch as expoFetch } from "expo/fetch";
import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { AppState } from "react-native";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { tabsFor, type Me } from "../src/access/roles.ts";
import { createHttp } from "../src/api/http.ts";
import { AppProvider, type AppServices } from "../src/app-context.tsx";
import { AuthProvider, useAuth } from "../src/auth/AuthProvider.tsx";
import { Loading, Problem } from "../src/components/ui.tsx";
import { classify } from "../src/api/http.ts";
import { CACHE_MAX_AGE_MS, createQueryClient, persister, trackAppState } from "../src/query.ts";
import { NoAccessScreen, SignInScreen, UnconfiguredScreen } from "../src/screens/gates.tsx";
import { colors } from "../src/theme.ts";

const fetcher = ((input: string, init?: RequestInit) => expoFetch(input, init as Parameters<typeof expoFetch>[1])) as unknown as typeof fetch;

export default function RootLayout() {
  return (
    <SafeAreaProvider style={{ backgroundColor: colors.bg }}>
      <StatusBar style="light" />
      <AuthProvider>
        <Gate />
      </AuthProvider>
    </SafeAreaProvider>
  );
}

function Gate() {
  const auth = useAuth();
  const [queryClient] = useState(createQueryClient);
  const name = auth.state.status === "signedIn" ? auth.state.name : null;

  useEffect(() => {
    const subscription = AppState.addEventListener("change", trackAppState);
    return () => subscription.remove();
  }, []);

  switch (auth.state.status) {
    case "loading":
      return <Loading />;
    case "unconfigured":
      return <UnconfiguredScreen missing={auth.state.missing} />;
    case "signedOut":
      return <SignInScreen failed={auth.state.error} onSignIn={() => void auth.signIn()} />;
    case "signedIn":
      if (auth.config === null) return <Loading />;
      return (
        <PersistQueryClientProvider client={queryClient} persistOptions={{ persister, maxAge: CACHE_MAX_AGE_MS }}>
          <Services name={name} onSignOut={() => { queryClient.clear(); void persister.removeClient(); void auth.signOut(); }} />
        </PersistQueryClientProvider>
      );
  }
}

/** Who the door says this person is, then the tabs they may see. */
function Services({ name, onSignOut }: { name: string | null; onSignOut(): void }) {
  const auth = useAuth();
  const config = auth.config!;
  const http = useMemo(() => {
    const make = (base: string, audience: "workbench" | "gateway") => createHttp({ base, audience, getToken: auth.getToken, onForbidden: () => auth.setForbidden(true), fetcher });
    return {
      workbench: make(config.workbenchUrl, "workbench"),
      gateway: make(config.gatewayUrl, "gateway"),
      liveGateway: config.liveGatewayUrl === null ? null : make(config.liveGatewayUrl, "gateway"),
    };
  }, [auth.getToken, auth.setForbidden, config]);

  const me = useQuery({ queryKey: ["me"], queryFn: () => http.workbench.json<Me>("/me"), staleTime: 60_000 });
  const services = useMemo<AppServices | null>(
    () =>
      me.data === undefined
        ? null
        : { config, ...http, me: me.data, userName: name, appVersion: Constants.expoConfig?.version ?? "—", signOut: onSignOut, now: () => new Date() },
    [config, http, me.data, name, onSignOut],
  );

  if (auth.forbidden) return <NoAccessScreen name={name} onSignOut={onSignOut} />;
  if (me.isPending) return <Loading />;
  if (services === null) return <Frame><Problem kind={classify(me.error)} onRetry={() => void me.refetch()} /></Frame>;
  if (tabsFor(services.me.roles).length === 0) return <NoAccessScreen name={name} onSignOut={onSignOut} />;
  return (
    <AppProvider value={services}>
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.bg } }} />
    </AppProvider>
  );
}

function Frame({ children }: { children: ReactNode }) {
  return <>{children}</>;
}
