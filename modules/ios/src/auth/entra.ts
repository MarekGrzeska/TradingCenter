// Signing in with Microsoft (Entra ID) from the phone (design D4): the authorisation code flow with PKCE in the system
// browser, back to tradingcenter://auth, for the app's own registration `app-tradingcenter-ios`. The sign-in asks for the
// workbench; the gateway's token is a later exchange of the same refresh token (a registration may ask for several APIs).
import * as AuthSession from "expo-auth-session";
import * as WebBrowser from "expo-web-browser";
import type { Audience, AppConfig } from "../config.ts";
import { RefreshRejected, type Exchanged, type Tokens } from "./session.ts";

WebBrowser.maybeCompleteAuthSession();

export const REDIRECT_URI = "tradingcenter://auth";

type SignInConfig = Pick<AppConfig, "tenantId" | "clientId" | "scopes">;

const authority = (config: SignInConfig) => `https://login.microsoftonline.com/${config.tenantId}`;

const discovery = (config: SignInConfig): AuthSession.DiscoveryDocument => ({
  authorizationEndpoint: `${authority(config)}/oauth2/v2.0/authorize`,
  tokenEndpoint: `${authority(config)}/oauth2/v2.0/token`,
  endSessionEndpoint: `${authority(config)}/oauth2/v2.0/logout`,
});

/** The API's scope plus what a refresh token and the account's name need. */
const scopesFor = (config: SignInConfig, audience: Audience): string[] => [config.scopes[audience], "openid", "profile", "offline_access"];

/** The name in an ID token's payload; null when there is none or it cannot be read. */
export function nameFromIdToken(idToken: string | undefined): string | null {
  const payload = idToken?.split(".")[1];
  if (payload === undefined) return null;
  try {
    const base64 = payload.replace(/-/g, "+").replace(/_/g, "/");
    const binary = atob(base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "="));
    const json = new TextDecoder().decode(Uint8Array.from(binary, (c) => c.charCodeAt(0)));
    const claims = JSON.parse(json) as { name?: unknown; preferred_username?: unknown };
    return typeof claims.name === "string" ? claims.name : typeof claims.preferred_username === "string" ? claims.preferred_username : null;
  } catch {
    return null;
  }
}

export function exchangedOf(response: AuthSession.TokenResponse): Exchanged {
  return {
    accessToken: response.accessToken,
    refreshToken: response.refreshToken ?? "",
    expiresAt: (response.issuedAt + (response.expiresIn ?? 3600)) * 1000,
    name: nameFromIdToken(response.idToken),
  };
}

/** Opens Microsoft's sign-in; null when the operator closes it. */
export async function signIn(config: SignInConfig): Promise<Tokens | null> {
  const doc = discovery(config);
  const request = new AuthSession.AuthRequest({
    clientId: config.clientId,
    scopes: scopesFor(config, "workbench"),
    redirectUri: REDIRECT_URI,
    usePKCE: true,
    responseType: AuthSession.ResponseType.Code,
    extraParams: { prompt: "select_account" },
  });
  const result = await request.promptAsync(doc);
  if (result.type === "cancel" || result.type === "dismiss") return null;
  if (result.type !== "success" || typeof result.params.code !== "string") {
    throw new Error(result.type === "error" ? (result.error?.message ?? "sign-in failed") : "sign-in failed");
  }
  const response = await AuthSession.exchangeCodeAsync(
    { clientId: config.clientId, code: result.params.code, redirectUri: REDIRECT_URI, extraParams: { code_verifier: request.codeVerifier ?? "" } },
    doc,
  );
  const first = exchangedOf(response);
  return {
    refreshToken: first.refreshToken,
    name: first.name,
    access: { workbench: { accessToken: first.accessToken, expiresAt: first.expiresAt } },
  };
}

/** The refresh token exchanged for the token of one API. */
export async function refresh(config: SignInConfig, refreshToken: string, audience: Audience): Promise<Exchanged> {
  try {
    const response = await AuthSession.refreshAsync({ clientId: config.clientId, refreshToken, scopes: scopesFor(config, audience) }, discovery(config));
    return exchangedOf(response);
  } catch (error) {
    // A refusal from Microsoft (expired, revoked, the account removed) versus the network being away.
    const code = (error as { code?: unknown }).code;
    if (code === "invalid_grant" || code === "interaction_required") throw new RefreshRejected(String(code));
    throw error;
  }
}

/** Ends the Microsoft session in the system browser; best effort, the tokens are gone from the phone anyway. */
export async function signOutOfMicrosoft(config: SignInConfig): Promise<void> {
  const url = `${discovery(config).endSessionEndpoint}?post_logout_redirect_uri=${encodeURIComponent(REDIRECT_URI)}`;
  try {
    await WebBrowser.openAuthSessionAsync(url, REDIRECT_URI);
  } catch {
    // The browser could not open: nothing more to do.
  }
}
