import {
  BrowserAuthError,
  InteractionRequiredAuthError,
  PublicClientApplication,
  type AccountInfo,
} from "@azure/msal-browser";
import { broadcastResponseToMainFrame } from "@azure/msal-browser/redirect-bridge";
import type { EntraConfig } from "../data/config";
import { SIGN_IN_ATTEMPTED_KEY } from "./autoSignIn";
import {
  createListeners,
  noIdentity,
  SignedOut,
  type Identity,
  type IdentityState,
} from "./identity";

/**
 * The only file that knows Entra exists. One `Identity` per module, sharing the account and the state: each back end
 * accepts a token minted for its own audience. Redirect over popup, `sessionStorage` over either alternative.
 */
export interface EntraIdentities {
  /** Resolves the redirect the operator is arriving back from. Called once, by
   *  `main.tsx`, before the app mounts. */
  initialize(): Promise<void>;
  /** An `Identity` for one module's audience. `null` — the module has no scope
   *  configured — gives the no-credential identity rather than somebody else's token. */
  for(scope: string | null): Identity;
  /** The shared sign-in state, for the shell. Any module's identity would answer the
   *  same; this one is named so nothing has to pick a module to ask. */
  shared: Identity;
}

/**
 * msal-browser v5 no longer reads a silent renewal's answer out of its hidden iframe: the page Entra sends the iframe
 * back to has to post it, or every renewal past the refresh token's 24 hours ends in `timed_out`.
 */
export function isAuthResponseInFrame(win: Window): boolean {
  if (win.parent === win) return false;
  const fields = new URLSearchParams(`${win.location.hash.slice(1)}&${win.location.search.slice(1)}`);
  return fields.has("state") && (fields.has("code") || fields.has("error"));
}

/** Called before anything else on the page: in the iframe the app must not mount, only answer. */
export async function answerSilentRenewal(win: Window = window): Promise<boolean> {
  if (!isAuthResponseInFrame(win)) return false;
  await broadcastResponseToMainFrame().catch((cause: unknown) => {
    console.error("could not hand the renewal back to the page", cause);
  });
  return true;
}

const PICK_ACCOUNT_KEY = "tc.terminal.pick-account";

function setMarker(key: string): void {
  try {
    window.sessionStorage.setItem(key, "1");
  } catch {
    /* blocked storage: the person is asked at sign-in anyway, only the extra prompt is lost */
  }
}

function takeMarker(key: string): boolean {
  try {
    const found = window.sessionStorage.getItem(key) !== null;
    window.sessionStorage.removeItem(key);
    return found;
  } catch {
    return false;
  }
}

export function createEntraIdentities(config: EntraConfig): EntraIdentities {
  const listeners = createListeners();

  const msal = new PublicClientApplication({
    auth: {
      clientId: config.clientId,
      authority: `https://login.microsoftonline.com/${config.tenantId}`,
      // Spelled out rather than left to MSAL's default, which has no trailing slash — and Azure will not
      // register a redirect URI without one when there is no path segment.
      redirectUri: `${window.location.origin}/`,
    },
    cache: { cacheLocation: "sessionStorage" },
  });

  let account: AccountInfo | null = null;
  let state: IdentityState = "signed-out";

  function moveTo(next: IdentityState): void {
    if (next === state) return;
    state = next;
    listeners.notify(state);
  }

  function adopt(next: AccountInfo | null): void {
    account = next;
    if (next) msal.setActiveAccount(next);
    moveTo(next ? "signed-in" : "signed-out");
  }

  /** Resolves the redirect the operator is arriving back from, and otherwise picks up a session already in
   *  storage. Must finish before the app mounts: a token asked for mid-redirect belongs to nobody yet. */
  async function initialize(): Promise<void> {
    await msal.initialize();
    const redirect = await msal.handleRedirectPromise();
    adopt(redirect?.account ?? msal.getActiveAccount() ?? msal.getAllAccounts()[0] ?? null);
  }

  async function acquire(scope: string, forceRefresh: boolean): Promise<string> {
    if (!account) throw new SignedOut();
    try {
      const result = await msal.acquireTokenSilent({
        scopes: [scope],
        account,
        forceRefresh,
      });
      moveTo("signed-in");
      return result.accessToken;
    } catch (cause) {
      // The account itself is gone: there is no session, whichever module was being asked
      // for. This one really is a sign-out.
      if (cause instanceof BrowserAuthError && cause.errorCode === "no_account_error") {
        adopt(null);
        throw new SignedOut();
      }

      // Interaction required is *per resource* now that each module has its own audience. Dropping the
      // shared account here would let a missing consent for one back end sign the operator out of all of them.
      if (cause instanceof InteractionRequiredAuthError) {
        if (scope === config.scopes.archive) {
          adopt(null);
          throw new SignedOut();
        }
        throw cause;
      }

      // Anything else — a network blip on the token endpoint — is not a signed-out session and must not be
      // reported as one, or a flaky minute would send somebody through a sign-in they did not need.
      throw cause;
    }
  }

  /** Everything except the token is shared: one operator, one session, one state. */
  function identityFor(scope: string): Identity {
    return {
      state: () => state,
      subscribe: listeners.add,
      token: () => acquire(scope, false),
      refresh: () => acquire(scope, true),
      signIn,
      signOut,
    };
  }

  function signIn(): void {
    // The archive's scope, because sign-in has to name one resource and this is the one every deployment
    // configures. The rest are acquired silently, which the pre-authorizations are what make possible.
    // After a sign-out the account is asked for: Entra keeps its own session, and without this it signs the same
    // account straight back in, which reads as "sign out did nothing".
    const afterSignOut = takeMarker(PICK_ACCOUNT_KEY);
    void msal.loginRedirect({
      scopes: [config.scopes.archive],
      ...(afterSignOut ? { prompt: "select_account" } : {}),
    });
  }

  function signOut(): void {
    // The page comes back from Entra signed out and stays that way until the person chooses to sign in: the automatic
    // sign-in would otherwise undo this before anything was seen.
    setMarker(SIGN_IN_ATTEMPTED_KEY);
    setMarker(PICK_ACCOUNT_KEY);
    // `postLogoutRedirectUri` is the registered redirect URI, so Entra accepts it; the sessionStorage cache — every token
    // this tab holds, Graph's included — goes with the logout.
    void msal.logoutRedirect({
      ...(account ? { account } : {}),
      postLogoutRedirectUri: `${window.location.origin}/`,
    });
  }

  return {
    initialize,
    for: (scope) => (scope === null ? noIdentity : identityFor(scope)),
    shared: identityFor(config.scopes.archive),
  };
}
