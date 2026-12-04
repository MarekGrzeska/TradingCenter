// Where the back ends are and what signing in needs: everything comes from the environment at build time
// (`app.config.ts` copies it into `extra`), because nothing here is secret and the app has no server of its own to ask.
import Constants from "expo-constants";

export type Audience = "workbench" | "gateway";

export interface AppConfig {
  tenantId: string;
  clientId: string;
  /** The scope each API is asked for, `api://…/access_as_user`. */
  scopes: Record<Audience, string>;
  workbenchUrl: string;
  gatewayUrl: string;
  /** The live account's gateway; absent where the build does not know it, and then the app shows no live account. */
  liveGatewayUrl: string | null;
}

const extra = (Constants.expoConfig?.extra ?? {}) as Record<string, string | undefined>;

const trimmed = (value: string | undefined): string => (value ?? "").replace(/\/+$/, "");

/** The configuration, or the names of what the build lacks. */
export function readConfig(source: Record<string, string | undefined> = extra): { config: AppConfig } | { missing: string[] } {
  const required = {
    tenantId: source["tenantId"],
    clientId: source["clientId"],
    workbenchScope: source["workbenchScope"],
    gatewayScope: source["gatewayScope"],
    workbenchUrl: trimmed(source["workbenchUrl"]),
    gatewayUrl: trimmed(source["gatewayUrl"]),
  };
  const missing = Object.entries(required)
    .filter(([, value]) => !value)
    .map(([name]) => name);
  if (missing.length > 0) return { missing };
  return {
    config: {
      tenantId: required.tenantId!,
      clientId: required.clientId!,
      scopes: { workbench: required.workbenchScope!, gateway: required.gatewayScope! },
      workbenchUrl: required.workbenchUrl,
      gatewayUrl: required.gatewayUrl,
      liveGatewayUrl: trimmed(source["liveGatewayUrl"]) || null,
    },
  };
}
