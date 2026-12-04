// The app's sign-in state: loading → unconfigured | signed out | signed in, plus "forbidden" when a door says the account
// has no role. Signing out runs the sign-out hooks (unregistering the phone from push), clears the Keychain and the cache.
import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { type AppConfig, type Audience, readConfig } from "../config.ts";
import * as entra from "./entra.ts";
import { keychainStore } from "./keychain.ts";
import { createSession, SignInRequired, type Session } from "./session.ts";

export type AuthState =
  | { status: "loading" }
  | { status: "unconfigured"; missing: string[] }
  | { status: "signedOut"; error: boolean }
  | { status: "signedIn"; name: string | null };

export interface Auth {
  state: AuthState;
  config: AppConfig | null;
  forbidden: boolean;
  signIn(): Promise<void>;
  signOut(): Promise<void>;
  getToken(audience: Audience, options?: { force?: boolean }): Promise<string>;
  setForbidden(value: boolean): void;
  /** Runs before the tokens are cleared on sign-out. */
  onSignOut(hook: () => Promise<void> | void): () => void;
}

const AuthContext = createContext<Auth | null>(null);

export function useAuth(): Auth {
  const auth = useContext(AuthContext);
  if (auth === null) throw new Error("useAuth outside AuthProvider");
  return auth;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: "loading" });
  const [forbidden, setForbidden] = useState(false);
  const [config, setConfig] = useState<AppConfig | null>(null);
  const session = useRef<Session | null>(null);
  const hooks = useRef(new Set<() => Promise<void> | void>());

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const read = readConfig();
      if ("missing" in read) return setState({ status: "unconfigured", missing: read.missing });
      setConfig(read.config);
      session.current = createSession({ store: keychainStore, refresh: (token, audience) => entra.refresh(read.config, token, audience) });
      try {
        const tokens = await keychainStore.read();
        if (!cancelled) setState(tokens === null ? { status: "signedOut", error: false } : { status: "signedIn", name: tokens.name });
      } catch {
        if (!cancelled) setState({ status: "signedOut", error: true });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const signIn = useCallback(async () => {
    if (config === null) return;
    try {
      const tokens = await entra.signIn(config);
      if (tokens === null) return;
      await keychainStore.write(tokens);
      setForbidden(false);
      setState({ status: "signedIn", name: tokens.name });
    } catch {
      setState({ status: "signedOut", error: true });
    }
  }, [config]);

  const signOut = useCallback(async () => {
    for (const hook of hooks.current) {
      try {
        await hook();
      } catch {
        // A hook that fails (no network) must not keep the operator signed in.
      }
    }
    await keychainStore.clear();
    setForbidden(false);
    setState({ status: "signedOut", error: false });
    if (config !== null) await entra.signOutOfMicrosoft(config);
  }, [config]);

  const getToken = useCallback(async (audience: Audience, options?: { force?: boolean }) => {
    if (session.current === null) throw new SignInRequired();
    try {
      return await session.current.getToken(audience, options);
    } catch (error) {
      if (error instanceof SignInRequired) setState({ status: "signedOut", error: false });
      throw error;
    }
  }, []);

  const onSignOut = useCallback((hook: () => Promise<void> | void) => {
    hooks.current.add(hook);
    return () => {
      hooks.current.delete(hook);
    };
  }, []);

  const value = useMemo<Auth>(
    () => ({ state, config, forbidden, signIn, signOut, getToken, setForbidden, onSignOut }),
    [state, config, forbidden, signIn, signOut, getToken, onSignOut],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
